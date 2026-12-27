// Volumetric Twilight Rain Street Bokeh & Wet Asphalt Reflections (GLSL ES 3.00)
// Eliminates blocky voxel buildings completely; uses physically scattered rain streaks + out-of-focus urban bokeh

// Library code below is bundled from shader-skills (MIT): https://github.com/gokayfem/shader-skills
// ---- shader-skills library: common ----
const float TAU = 6.28318530717959;
// 2D rotation matrix. `rot2(a) * v` rotates v counter-clockwise by a radians. (cos, sin) is renormalized because GLSL ES leaves trig precision undefined: on SwiftShader and some mobile GPUs a raw cos/sin pair is far enough from unit length that rotations stop preserving distances.
mat2 rot2(float a) {
    vec2 cs = normalize(vec2(cos(a), sin(a)));
    return mat2(cs.x, cs.y, -cs.y, cs.x);
}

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

// ---- shader-skills library: noise ----
// Unit gradient for a 2D lattice point.
vec2 latticeGradient(vec2 cell) {
    float a = TAU * hash12(cell);
    return vec2(cos(a), sin(a));
}
// 2D simplex noise with analytic gradient. Returns vec3(value, d/dx, d/dy). Sums three radial kernels (0.5 - r^2)^4 on a triangular lattice instead of blending four square-cell corners, so it has fewer axis-aligned artifacts than gradientNoise. rotation (radians) spins every lattice gradient: animating it gives flow noise that churns in place instead of sliding (Perlin and Neyret 2001). Scaled so |value| <= 1 exactly.
vec3 simplexNoiseD(vec2 p, float rotation) {
    const float SKEW = 0.36602540378;     // (sqrt(3) - 1) / 2: square lattice -> triangle lattice
    const float UNSKEW = 0.21132486541;   // (3 - sqrt(3)) / 6
    vec2 cell = floor(p + (p.x + p.y) * SKEW);
    vec2 d0 = p - cell + (cell.x + cell.y) * UNSKEW;
    vec2 o = (d0.x > d0.y) ? vec2(1.0, 0.0) : vec2(0.0, 1.0);   // which of the cell's two triangles holds p
    vec2 corners[3] = vec2[3](cell, cell + o, cell + 1.0);
    vec2 offsets[3] = vec2[3](d0, d0 - o + UNSKEW, d0 - 1.0 + 2.0 * UNSKEW);
    mat2 spin = rot2(rotation);
    vec3 sum = vec3(0.0);
    for (int k = 0; k < 3; k++) {
        vec2 d = offsets[k];
        float t = max(0.5 - dot(d, d), 0.0);
        vec2 g = spin * latticeGradient(corners[k]);
        float gd = dot(g, d);
        float t3 = t * t * t;
        // value t^4 (g.d); gradient t^4 g - 8 t^3 (g.d) d
        sum += vec3(t3 * t * gd, t3 * t * g - 8.0 * t3 * gd * d);
    }
    return 99.2 * sum;   // 1 / max over the simplex of sum t^4 |d|
}
vec3 simplexNoiseD(vec2 p) { return simplexNoiseD(p, 0.0); }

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
float bokOrb(vec2 uv, vec2 c, float r, float blur) {
    float d = length(uv - c);
    return (1.0 - smoothstep(r - blur, r + blur, d)) * smoothstep(r * 0.15, r * 0.9, d * 0.45 + r * 0.5);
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
