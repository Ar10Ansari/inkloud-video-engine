import { GRADE_POST_GLSL } from "./grade_post_src.js";

export function createAdaptiveGradePass(width, height) {
  const glCanvas = document.createElement("canvas");
  glCanvas.width = width;
  glCanvas.height = height;

  const gl = glCanvas.getContext("webgl2", { antialias: false, preserveDrawingBuffer: true });
  if (!gl) throw new Error("WebGL2 unavailable for MVE V2 adaptive grade pass");

  const vsSrc = `#version 300 es
    in vec2 aPos;
    void main() { gl_Position = vec4(aPos, 0.0, 1.0); }
  `;
  const fsSrc = `#version 300 es
    precision highp float;
    precision highp int;
    uniform vec3 iResolution;
    uniform float iTime;
    uniform float iTimeDelta;
    uniform float iFrameRate;
    uniform int iFrame;
    uniform vec4 iMouse;
    uniform vec4 iDate;
    uniform float iChannelTime[4];
    uniform vec3 iChannelResolution[4];
    uniform sampler2D iChannel0;
    uniform sampler2D iChannel1;
    uniform sampler2D iChannel2;
    uniform sampler2D iChannel3;
    out vec4 fragOut;
    ${GRADE_POST_GLSL}
    void main() { mainImage(fragOut, gl_FragCoord.xy); fragOut.a = 1.0; }
  `;

  function compile(type, src) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      throw new Error("GLSL compile failure: " + (gl.getShaderInfoLog(sh) || ""));
    }
    return sh;
  }

  const prog = gl.createProgram();
  gl.attachShader(prog, compile(gl.VERTEX_SHADER, vsSrc));
  gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, fsSrc));
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    throw new Error("GLSL link failure: " + (gl.getProgramInfoLog(prog) || ""));
  }

  const vbo = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const posLoc = gl.getAttribLocation(prog, "aPos");
  gl.enableVertexAttribArray(posLoc);
  gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 0, 0);

  function mkTex(linear = true) {
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, linear ? gl.LINEAR : gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, linear ? gl.LINEAR : gl.NEAREST);
    return tex;
  }

  const texA = mkTex(true);
  const texB = mkTex(true);
  const texParams = mkTex(false);
  const paramData = new Uint8Array(16); // 4x1 RGBA8

  const uRes = gl.getUniformLocation(prog, "iResolution");
  const uTime = gl.getUniformLocation(prog, "iTime");
  const uFrame = gl.getUniformLocation(prog, "iFrame");
  const uCh0 = gl.getUniformLocation(prog, "iChannel0");
  const uCh1 = gl.getUniformLocation(prog, "iChannel1");
  const uCh2 = gl.getUniformLocation(prog, "iChannel2");

  return {
    renderFrame(imgA, imgB, t, params) {
      gl.useProgram(prog);
      gl.viewport(0, 0, width, height);

      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, texA);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, imgA);

      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, texB);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, imgB || imgA);

      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      const u8 = (x) => Math.max(0, Math.min(255, Math.round(x * 255)));
      const [sr, sg, sb] = params.shadowRgb;
      const [hr, hg, hb] = params.highlightRgb;

      // Pixel 0: (shadowRGB, contrast * 0.5)
      paramData[0] = u8(sr); paramData[1] = u8(sg); paramData[2] = u8(sb); paramData[3] = u8(params.contrast * 0.5);
      // Pixel 1: (highlightRGB, saturation * 0.5)
      paramData[4] = u8(hr); paramData[5] = u8(hg); paramData[6] = u8(hb); paramData[7] = u8(params.saturation * 0.5);
      // Pixel 2: (transProgress, transMode * 0.1, bass, (camZoom - 0.8) / 0.8)
      paramData[8] = u8(params.transProgress);
      paramData[9] = u8(params.transMode * 0.1);
      paramData[10] = u8(params.bass);
      paramData[11] = u8((params.camZoom - 0.8) / 0.8);
      // Pixel 3: (camPan.x + 0.5, camPan.y + 0.5, cutKick, 1)
      paramData[12] = u8(params.camPanX + 0.5);
      paramData[13] = u8(params.camPanY + 0.5);
      paramData[14] = u8(params.cutKick || 0.0);
      paramData[15] = 255;

      gl.activeTexture(gl.TEXTURE2);
      gl.bindTexture(gl.TEXTURE_2D, texParams);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 4, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, paramData);

      gl.uniform3f(uRes, width, height, 1.0);
      gl.uniform1f(uTime, t);
      gl.uniform1i(uFrame, Math.floor(t * 24));
      gl.uniform1i(uCh0, 0);
      gl.uniform1i(uCh1, 1);
      gl.uniform1i(uCh2, 2);

      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      gl.finish();
      return glCanvas;
    },
  };
}
