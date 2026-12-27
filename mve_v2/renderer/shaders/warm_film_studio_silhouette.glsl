// Charcoal Green Warm 16mm Optical Studio Atmosphere with Volumetric Dust Motes (GLSL ES 3.00)

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    vec2 u0 = fragCoord / iResolution.xy;
    float t = iTime;

    float r = length(uv);
    float centerLift = exp(-r * r * 1.9);
    float vig = smoothstep(0.45, 1.45, r);
    // Warm charcoal-green studio room base
    vec3 col = vec3(0.015, 0.023, 0.019) * (1.0 + 0.35 * centerLift - 0.30 * vig);

    // Slow shifting diagonal tungsten window light shaft
    float shaftCoord = dot(uv, normalize(vec2(0.72, -0.45))) + 0.06 * sin(t * 0.28);
    float shaft = exp(-shaftCoord * shaftCoord * 6.5) * smoothstep(-0.7, 0.5, uv.y);
    col += vec3(0.038, 0.030, 0.022) * shaft;

    // Soft floating out-of-focus sunlit dust particles
    for (int i = 0; i < 28; i++) {
        float fi = float(i);
        vec2 h = hash22(vec2(fi, 19.0));
        vec2 mp = (h - 0.5) * vec2(2.4, 1.5);
        mp.x += 0.14 * sin(t * (0.2 + h.x * 0.3) + fi);
        mp.y = mod(mp.y + t * (0.04 + h.y * 0.05) + 0.9, 1.8) - 0.9;
        float rad = mix(0.006, 0.022, h.x * h.y);
        float dust = 1.0 - smoothstep(rad * 0.1, rad, length(uv - mp));
        col += vec3(0.28, 0.22, 0.17) * dust * (0.25 + 0.75 * shaft) * 0.22;
    }

    int qFrame = int(floor(t * 24.0 + 0.001));
    float g = (hash12(floor(fragCoord * 0.85) + float(qFrame % 512) * 31.0) - 0.5) * 0.012;
    col = max(col + vec3(g), vec3(0.0));
    col = linearToSrgb(tonemapAgX(col * 1.15)) + ditherTPDF(fragCoord, qFrame);
    fragColor = vec4(col, 1.0);
}
