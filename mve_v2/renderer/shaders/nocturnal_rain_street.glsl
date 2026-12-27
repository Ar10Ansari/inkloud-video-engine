// Volumetric Twilight Rain Street Bokeh & Wet Asphalt Reflections (GLSL ES 3.00)
// Eliminates blocky voxel buildings completely; uses physically scattered rain streaks + out-of-focus urban bokeh

float bokOrb(vec2 uv, vec2 c, float r, float blur) {
    float d = length(uv - c);
    return exp(-pow(d / max(0.02, r * (0.8 + blur)), 2.2));
}

float rainLayer(vec2 uv, float scale, float speed, float t, float seed) {
    vec2 st = uv * vec2(scale, scale * 0.16);
    st.y += t * speed;
    vec2 id = floor(st);
    float rnd = hash12(id + seed);
    st.x += (rnd - 0.5) * 0.45;
    vec2 gv = fract(st) - 0.5;
    float drop = (1.0 - smoothstep(0.008, 0.065, abs(gv.x))) * (1.0 - smoothstep(0.05, 0.42, abs(gv.y)));
    return drop * step(0.62, rnd);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float t = iTime;
    float bass = clamp(iMouse.x, 0.0, 1.0);

    // Rich nocturnal film backdrop (zero banding rings)
    float hor = smoothstep(-0.35, 0.65, uv.y);
    vec3 skyCol = mix(vec3(0.018, 0.032, 0.058), vec3(0.004, 0.008, 0.018), hor);
    vec3 col = skyCol;

    // Out-of-focus cinematic sodium & cyan streetlight bokeh orbs above wet horizon
    for (int i = 0; i < 22; i++) {
        float fi = float(i);
        vec2 h = hash22(vec2(fi, 41.0));
        float bx = (h.x - 0.5) * 2.2 + 0.04 * sin(t * 0.25 + fi);
        float by = 0.04 + h.y * 0.72;
        float rad = mix(0.035, 0.16, h.x * h.y);
        float blur = rad * (0.35 + 0.45 * fract(fi * 0.618));
        float orb = bokOrb(uv, vec2(bx, by), rad, blur);
        vec3 lamp = mix(vec3(1.15, 0.56, 0.20), vec3(0.28, 0.64, 0.95), step(0.68, fract(fi * 0.37)));
        col += lamp * orb * (0.045 + 0.025 * bass) / (rad * 8.0 + 0.4);
    }

    // Wet cobblestone/asphalt lower plane (uv.y < 0.0) with rippling vertical reflections
    if (uv.y < 0.06) {
        float roadMask = 1.0 - smoothstep(-0.08, 0.06, uv.y);
        float depth = 0.25 / max(0.04, -uv.y + 0.06);
        vec3 rip = simplexNoiseD(vec2(uv.x * depth * 0.45, depth * 0.28 - t * 0.6), t * 1.4);
        vec2 ruv = vec2(uv.x + rip.y * 0.018, -uv.y * 0.85 + rip.z * 0.012);
        vec3 refl = vec3(0.006, 0.010, 0.018);
        for (int i = 0; i < 12; i++) {
            float fi = float(i);
            vec2 h = hash22(vec2(fi, 41.0));
            float bx = (h.x - 0.5) * 2.1;
            float spread = exp(-abs(ruv.x - bx) * 6.5) * exp(-max(0.0, ruv.y) * 1.8);
            vec3 lamp = mix(vec3(0.72, 0.34, 0.12), vec3(0.18, 0.42, 0.68), step(0.68, fract(fi * 0.37)));
            refl += lamp * spread * (0.14 + 0.08 * sin(depth * 4.0 + rip.x * 3.0));
        }
        col = mix(col, refl, roadMask);
    }

    // Parallax rainfall streaks
    float rFar = rainLayer(uv + vec2(uv.y * 0.08, 0.0), 34.0, 4.8, t, 11.0);
    float rNear = rainLayer(uv + vec2(uv.y * 0.09, 0.0), 19.0, 7.6, t, 73.0);
    col += vec3(0.32, 0.42, 0.55) * (rFar * 0.14 + rNear * 0.24);

    col = tonemapAgX(col * 1.15);
    col = linearToSrgb(col) + ditherTPDF(fragCoord, iFrame);
    fragColor = vec4(col, 1.0);
}
