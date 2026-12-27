// Charcoal Green Warm 16mm Optical Studio Atmosphere with Volumetric Dust Motes (GLSL ES 3.00)

// Library code below is bundled from shader-skills (MIT): https://github.com/gokayfem/shader-skills
// ---- shader-skills library: hash ----
// PCG-style 1D integer hash.
uint pcgHash(uint v) {
    uint state = v * 747796405u + 2891336453u;
    uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
    return (word >> 22u) ^ word;
}
// 3D integer hash, three decorrelated outputs.
uvec3 pcg3d(uvec3 v) {
    v = v * 1664525u + 1013904223u;
    v.x += v.y * v.z;
    v.y += v.z * v.x;
    v.z += v.x * v.y;
    v ^= v >> 16u;
    v.x += v.y * v.z;
    v.y += v.z * v.x;
    v.z += v.x * v.y;
    return v;
}
// Map a uint to [0,1) using the top 24 bits, so the result can never round up to 1.0.
float uintToUnit(uint h) { return float(h >> 8u) * (1.0 / 16777216.0); }
vec2 uintToUnit(uvec2 h) { return vec2(h >> 8u) * (1.0 / 16777216.0); }
vec3 uintToUnit(uvec3 h) { return vec3(h >> 8u) * (1.0 / 16777216.0); }
vec4 uintToUnit(uvec4 h) { return vec4(h >> 8u) * (1.0 / 16777216.0); }
// Random float in [0,1) for an integer-valued 2D input.
float hash12(vec2 p) {
    uvec2 q = uvec2(ivec2(floor(p)));
    return uintToUnit(pcgHash(q.x + pcgHash(q.y)));
}
// Random vec2 in [0,1)^2 for an integer-valued 2D input.
vec2 hash22(vec2 p) {
    ivec2 q = ivec2(floor(p));
    return uintToUnit(pcg3d(uvec3(q.x, q.y, 0x2545u))).xy;
}

// ---- shader-skills library: color ----
// Exact sRGB encode (OETF): linear -> display [0,1]. Apply exactly once, after tonemapping. pow(c, 1/2.2) is visibly wrong near black (0.001 encodes to 0.013 here vs 0.043 with 2.2).
vec3 linearToSrgb(vec3 c) {
    c = max(c, 0.0);
    return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
}

// ---- shader-skills library: tonemap ----
// AgX: log encoding plus a sigmoid inside an inset/outset gamut. Mid-grey 0.18 maps to about 0.5 display. Minimal implementation after Troy Sobotka's AgX and Benjamin Wrensch's polynomial fit (both MIT).
vec3 tonemapAgX(vec3 c) {
    const mat3 inset = mat3(0.842479062253094, 0.0423282422610123, 0.0423756549057051,
                            0.0784335999999992, 0.878468636469772, 0.0784336,
                            0.0792237451477643, 0.0791661274605434, 0.879142973793104);
    const mat3 outset = mat3(1.19687900512017, -0.0528968517574562, -0.0529716355144438,
                             -0.0980208811401368, 1.15190312990417, -0.0980434501171241,
                             -0.0990297440797205, -0.0989611768448433, 1.15107367264116);
    const float minEv = -12.47393, maxEv = 4.026069;
    c = inset * max(c, 0.0);
    c = clamp((log2(max(c, 1e-10)) - minEv) / (maxEv - minEv), 0.0, 1.0);
    vec3 x2 = c * c, x4 = x2 * x2;
    c = 15.5 * x4 * x2 - 40.14 * x4 * c + 31.96 * x4 - 6.868 * x2 * c + 0.4298 * x2 + 0.1191 * c - 0.00232;
    c = outset * c;
    return pow(max(c, 0.0), vec3(2.2));
}

// ---- shader-skills library: post ----
// Triangular-PDF dither of +-1 LSB for 8-bit output. Add AFTER linearToSrgb, right before writing fragColor.
vec3 ditherTPDF(vec2 fragCoord, int frame) {
    vec2 r = hash22(vec2(floor(fragCoord) + 7919.0 * float(frame % 1024)));
    return vec3((r.x + r.y - 1.0) / 255.0);
}

// ---- shader ----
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
