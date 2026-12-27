// Volumetric Stage Haze & Sweeping Warm Spotlight Beams (GLSL ES 3.00)

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float t = iTime;
    float bass = clamp(iMouse.x, 0.0, 1.0);

    vec3 col = vec3(0.012, 0.015, 0.014);
    float haze = 0.5 + 0.5 * fbm(uv * 2.2 + vec2(t * 0.12, -t * 0.06), 4);

    // Two gentle overlapping volumetric concert stage light cones from above
    for (int i = 0; i < 2; i++) {
        float fi = float(i);
        vec2 src = vec2((fi == 0.0 ? -0.45 : 0.45) + 0.15 * sin(t * 0.32 + fi * 2.0), 1.35);
        vec2 d = uv - src;
        vec2 aim = normalize(vec2((fi == 0.0 ? 0.22 : -0.22) + 0.12 * cos(t * 0.26 + fi), -1.0));
        float proj = max(0.01, dot(d, aim));
        float perp = length(d - aim * proj);
        float cone = exp(-pow(perp / (0.14 + proj * 0.26), 2.0)) * exp(-proj * 0.42);
        vec3 beamCol = (fi == 0.0) ? vec3(0.75, 0.26, 0.14) : vec3(0.88, 0.62, 0.36);
        col += beamCol * cone * (0.22 + 0.45 * haze) * (0.85 + 0.25 * bass);
    }

    col = linearToSrgb(tonemapAgX(col)) + ditherTPDF(fragCoord, iFrame);
    fragColor = vec4(col, 1.0);
}
