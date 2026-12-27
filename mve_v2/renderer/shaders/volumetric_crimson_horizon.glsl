// Volumetric Crimson Smoke Horizon & Floating Embers (GLSL ES 3.00)

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float t = iTime;
    float bass = clamp(iMouse.x, 0.0, 1.0);

    vec2 p = uv * 1.35;
    float warp = fbm(p + vec2(t * 0.09, -t * 0.14), 4);
    float smoke = 0.5 + 0.5 * fbm(p * 1.4 + vec2(warp * 0.85, -t * 0.22), 5);
    float horizon = exp(-pow(uv.y + 0.22, 2.0) * 3.8);

    vec3 bg = mix(vec3(0.012, 0.003, 0.004), vec3(0.11, 0.014, 0.010), horizon * (0.7 + 0.3 * bass));
    vec3 col = mix(bg, vec3(0.24, 0.032, 0.018), smoothstep(0.32, 0.85, smoke) * (0.35 + 0.65 * horizon));

    // Glowing rising embers with depth trails
    for (int i = 0; i < 32; i++) {
        float fi = float(i);
        vec2 h = hash22(vec2(fi, 93.0));
        float ex = (h.x - 0.5) * 2.5 + 0.18 * sin(t * (0.7 + h.y) + fi);
        float ey = mod(h.y * 2.0 + t * (0.18 + h.x * 0.24), 2.2) - 1.1;
        float rad = mix(0.004, 0.015, h.x * h.y);
        float core = exp(-length(uv - vec2(ex, ey)) / rad);
        col += vec3(1.8, 0.48, 0.12) * core * 0.38;
    }

    col = linearToSrgb(tonemapAgX(col)) + ditherTPDF(fragCoord, iFrame);
    fragColor = vec4(col, 1.0);
}
