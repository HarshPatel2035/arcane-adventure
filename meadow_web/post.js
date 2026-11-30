/**
 * Small "camera" pipeline written without three.js add-ons:
 *   scene -> HDR target (with depth) -> bright-pass + blur (bloom)
 *          -> soft blurred copy for distance haze (depth of field)
 *          -> final pass: bloom, far blur, warm grade, vignette, tone mapping.
 */
import * as THREE from './vendor/three.module.js';

const FULLSCREEN_VERT = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }';

function blurMaterial() {
  return new THREE.ShaderMaterial({
    uniforms: { source: { value: null }, step: { value: new THREE.Vector2() } },
    vertexShader: FULLSCREEN_VERT,
    // 9-tap gaussian along one axis.
    fragmentShader: `uniform sampler2D source; uniform vec2 step; varying vec2 vUv;
      void main(){
        vec3 c = texture2D(source, vUv).rgb * .227;
        c += (texture2D(source, vUv + step * 1.38).rgb + texture2D(source, vUv - step * 1.38).rgb) * .316;
        c += (texture2D(source, vUv + step * 3.23).rgb + texture2D(source, vUv - step * 3.23).rgb) * .070;
        gl_FragColor = vec4(c, 1.); }`,
    depthTest: false, depthWrite: false,
  });
}

export function createPost(renderer, scene, camera) {
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
  const quadScene = new THREE.Scene();
  quadScene.add(quad);
  const flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const options = { type: THREE.HalfFloatType, depthBuffer: false };

  const sceneTarget = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 });
  sceneTarget.depthTexture = new THREE.DepthTexture(1, 1);
  const half = [new THREE.WebGLRenderTarget(1, 1, options), new THREE.WebGLRenderTarget(1, 1, options)];
  const quarter = [new THREE.WebGLRenderTarget(1, 1, options), new THREE.WebGLRenderTarget(1, 1, options)];

  const bright = new THREE.ShaderMaterial({
    uniforms: { source: { value: null }, threshold: { value: 0.95 } },
    vertexShader: FULLSCREEN_VERT,
    fragmentShader: `uniform sampler2D source; uniform float threshold; varying vec2 vUv;
      void main(){ vec3 c = texture2D(source, vUv).rgb;
        float l = max(c.r, max(c.g, c.b));
        gl_FragColor = vec4(c * smoothstep(threshold, threshold + .6, l), 1.); }`,
    depthTest: false, depthWrite: false,
  });
  const copy = new THREE.ShaderMaterial({
    uniforms: { source: { value: null } }, vertexShader: FULLSCREEN_VERT,
    fragmentShader: 'uniform sampler2D source; varying vec2 vUv; void main(){ gl_FragColor = vec4(texture2D(source, vUv).rgb, 1.); }',
    depthTest: false, depthWrite: false,
  });
  const blur = blurMaterial();
  const final = new THREE.ShaderMaterial({
    uniforms: {
      scene: { value: null }, depth: { value: null }, bloom: { value: null }, soft: { value: null },
      near: { value: camera.near }, far: { value: camera.far }, focus: { value: 9 },
      bloomStrength: { value: 0.55 }, time: { value: 0 },
    },
    vertexShader: FULLSCREEN_VERT,
    fragmentShader: `
      #include <packing>
      uniform sampler2D scene; uniform sampler2D depth; uniform sampler2D bloom; uniform sampler2D soft;
      uniform float near; uniform float far; uniform float focus; uniform float bloomStrength;
      varying vec2 vUv;
      void main(){
        float z = -perspectiveDepthToViewZ(texture2D(depth, vUv).x, near, far);
        // Things well beyond the action melt into a soft, hazy background.
        float distant = smoothstep(focus * 1.6, focus * 5.0, z);
        vec2 off = (vUv - .5) * .0016;   // faint colour fringing toward the edges
        vec3 sharp = vec3(texture2D(scene, vUv + off).r, texture2D(scene, vUv).g, texture2D(scene, vUv - off).b);
        vec3 c = mix(sharp, texture2D(soft, vUv).rgb, distant * .85);
        c += texture2D(bloom, vUv).rgb * bloomStrength;
        // Warm, slightly richer grade.
        float l = dot(c, vec3(.2126, .7152, .0722));
        c = mix(vec3(l), c, 1.12) * vec3(1.03, 1.0, .96);
        gl_FragColor = vec4(c, 1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        float v = smoothstep(1.05, .35, length((vUv - .5) * vec2(1.25, 1.)));
        gl_FragColor.rgb *= mix(.72, 1., v);
      }`,
    depthTest: false, depthWrite: false,
  });
  final.toneMapped = true;

  function pass(material, target) {
    quad.material = material;
    renderer.setRenderTarget(target);
    renderer.render(quadScene, flat);
  }
  function blurInto(pair, width, height, source) {
    blur.uniforms.source.value = source;
    blur.uniforms.step.value.set(1 / width, 0);
    pass(blur, pair[1]);
    blur.uniforms.source.value = pair[1].texture;
    blur.uniforms.step.value.set(0, 1 / height);
    pass(blur, pair[0]);
  }
  let size = [1, 1];

  return {
    setSize(width, height) {
      const ratio = renderer.getPixelRatio();
      const w = Math.max(1, Math.floor(width * ratio)), h = Math.max(1, Math.floor(height * ratio));
      size = [w, h];
      sceneTarget.setSize(w, h);
      half.forEach(t => t.setSize(Math.ceil(w / 2), Math.ceil(h / 2)));
      quarter.forEach(t => t.setSize(Math.ceil(w / 4), Math.ceil(h / 4)));
    },
    set focus(distance) { final.uniforms.focus.value = distance; },
    render() {
      renderer.setRenderTarget(sceneTarget);
      renderer.render(scene, camera);
      const [w, h] = size;
      // Soft copy at half size for the distance blur.
      copy.uniforms.source.value = sceneTarget.texture;
      pass(copy, half[0]);
      blurInto(half, w / 2, h / 2, half[0].texture);
      // Bloom from the bright parts at quarter size, blurred twice for a wide glow.
      bright.uniforms.source.value = sceneTarget.texture;
      pass(bright, quarter[0]);
      blurInto(quarter, w / 4, h / 4, quarter[0].texture);
      blurInto(quarter, w / 4, h / 4, quarter[0].texture);
      Object.assign(final.uniforms, {});
      final.uniforms.scene.value = sceneTarget.texture;
      final.uniforms.depth.value = sceneTarget.depthTexture;
      final.uniforms.bloom.value = quarter[0].texture;
      final.uniforms.soft.value = half[0].texture;
      final.uniforms.near.value = camera.near;
      final.uniforms.far.value = camera.far;
      pass(final, null);
    },
  };
}
