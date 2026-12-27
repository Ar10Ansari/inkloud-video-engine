// Dual-Channel Adaptive Cinema Grade, Optical Transitions, Halation & TPDF Film Finish (GLSL ES 3.00)
// Pure Shadertoy uniform contract (glsl_tools compliant): per-frame parameters passed via 4x1 RGBA iChannel2 texture strip
// texelFetch(iChannel2, (0,0)) = (shadowRGB, contrast * 0.5)
// texelFetch(iChannel2, (1,0)) = (highlightRGB, saturation * 0.5)
// texelFetch(iChannel2, (2,0)) = (transProgress, transMode * 0.1, bass, (camZoom - 0.8) / 0.8)
// texelFetch(iChannel2, (3,0)) = (camPan.x + 0.5, camPan.y + 0.5, 0, 1)

// Library code below is bundled from shader-skills (MIT): https://github.com/gokayfem/shader-skills
// ---- shader-skills library: common ----
const float PI  = 3.14159265358979;
const float TAU = 6.28318530717959;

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
// Relative luminance of linear Rec.709 / sRGB color.
float luminance(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
// Scale saturation around luminance: 0 = grey, 1 = unchanged, > 1 = more saturated.
vec3 saturation(vec3 c, float s) { return mix(vec3(luminance(c)), c, s); }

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
vec3 srgbIn(vec3 c) {
    return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c));
}

vec2 cameraWarp(vec2 uv, float zoom, vec2 pan) {
    return clamp((uv - 0.5) / max(0.5, zoom) + 0.5 + pan, vec2(0.002), vec2(0.998));
}

vec3 sampleTransitionFrame(vec2 uv, float zoom, vec2 pan, float transP, int transMode) {
    vec2 uA = cameraWarp(uv, zoom, pan);
    vec2 uB = cameraWarp(uv, 1.0 + (zoom - 1.0) * 0.5, -pan * 0.4);
    float p = clamp(transP, 0.0, 1.0);

    if (transMode == 0 || p <= 0.001) {
        return srgbIn(texture(iChannel0, uA).rgb);
    }
    if (p >= 0.999) {
        return srgbIn(texture(iChannel1, uB).rgb);
    }

    if (transMode == 2) {
        // Whip-pan lateral velocity smear
        float blurAmt = sin(p * PI) * 0.042;
        vec3 acc = vec3(0.0);
        for (int k = -3; k <= 3; k++) {
            float off = float(k) * blurAmt;
            vec2 uk = clamp(mix(uA, uB, step(0.5, p)) + vec2(off, 0.0), vec2(0.002), vec2(0.998));
            vec3 smp = p < 0.5 ? texture(iChannel0, uk).rgb : texture(iChannel1, uk).rgb;
            acc += srgbIn(smp);
        }
        return acc / 7.0;
    }

    if (transMode == 4) {
        // Chromatic RGB aberration split cross-dissolve
        float sep = sin(p * PI) * 0.014;
        vec3 c0 = vec3(
            srgbIn(texture(iChannel0, clamp(uA + vec2(sep, 0.0), vec2(0.002), vec2(0.998))).rgb).r,
            srgbIn(texture(iChannel0, uA).rgb).g,
            srgbIn(texture(iChannel0, clamp(uA - vec2(sep, 0.0), vec2(0.002), vec2(0.998))).rgb).b
        );
        vec3 c1 = vec3(
            srgbIn(texture(iChannel1, clamp(uB - vec2(sep, 0.0), vec2(0.002), vec2(0.998))).rgb).r,
            srgbIn(texture(iChannel1, uB).rgb).g,
            srgbIn(texture(iChannel1, clamp(uB + vec2(sep, 0.0), vec2(0.002), vec2(0.998))).rgb).b
        );
        return mix(c0, c1, smoothstep(0.0, 1.0, p));
    }

    vec3 a = srgbIn(texture(iChannel0, uA).rgb);
    vec3 b = srgbIn(texture(iChannel1, uB).rgb);
    float m = smoothstep(0.0, 1.0, p);
    vec3 res = mix(a, b, m);

    if (transMode == 3) {
        float leak = sin(p * PI) * exp(-pow((uv.x - (1.0 - p)) * 2.4, 2.0));
        res += vec3(0.95, 0.42, 0.16) * leak * 0.14;
    } else if (transMode == 5) {
        res += vec3(0.08, 0.07, 0.06) * sin(p * PI);
    }
    return res;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 px = 1.0 / iResolution.xy;
    int qFrame = int(floor(iTime * 24.0 + 0.001));

    vec4 p0 = texelFetch(iChannel2, ivec2(0, 0), 0);
    vec4 p1 = texelFetch(iChannel2, ivec2(1, 0), 0);
    vec4 p2 = texelFetch(iChannel2, ivec2(2, 0), 0);
    vec4 p3 = texelFetch(iChannel2, ivec2(3, 0), 0);

    vec3 shadowTint = p0.rgb;
    float contrast = p0.a * 2.0;
    vec3 highlightTint = p1.rgb;
    float saturation = p1.a * 2.0;
    float transP = p2.r;
    int transMode = int(floor(p2.g * 10.0 + 0.5));
    float bass = p2.b;
    float camZoom = 0.8 + p2.a * 0.8;
    vec2 camPan = (p3.rg - 0.5) * 0.25;

    // Subtle 24fps 16mm gate weave + 2-frame transition optical RGB kick
    vec2 weave = (hash22(vec2(float(qFrame), 17.0)) - 0.5) * 0.45 * px;
    float cutKick = p3.b;
    vec2 baseUv = clamp(uv + weave, vec2(0.001), vec2(0.999));
    vec3 col = sampleTransitionFrame(baseUv, camZoom, camPan, transP, transMode);
    if (cutKick > 0.02) {
        vec2 kickOff = vec2(cutKick * 4.5, 0.0) * px;
        float kR = sampleTransitionFrame(clamp(baseUv + kickOff, vec2(0.001), vec2(0.999)), camZoom, camPan, transP, transMode).r;
        float kB = sampleTransitionFrame(clamp(baseUv - kickOff, vec2(0.001), vec2(0.999)), camZoom, camPan, transP, transMode).b;
        col.r = mix(col.r, kR, 0.65 * cutKick);
        col.b = mix(col.b, kB, 0.65 * cutKick);
    }

    // Optical highlight halation bloom
    vec3 halo = vec3(0.0);
    for (int i = 0; i < 6; i++) {
        float ang = float(i) * (TAU / 6.0);
        vec2 off = vec2(cos(ang), sin(ang)) * px * 5.0;
        vec3 s = srgbIn(texture(iChannel0, clamp(cameraWarp(uv, camZoom, camPan) + off, vec2(0.002), vec2(0.998))).rgb);
        halo += max(s - vec3(0.45), vec3(0.0));
    }
    col += (halo / 6.0) * vec3(0.24, 0.12, 0.08) * (1.0 + 0.35 * bass + 0.45 * cutKick);

    // Scene-adaptive gentle contrast with shadow-toe preservation & soft split-tone tint
    float lum = dot(col, vec3(0.2126, 0.7152, 0.0722));
    col = mix(vec3(lum), col, saturation);
    col = (col - 0.10) * mix(1.0, contrast, 0.65) + 0.10;
    col = max(col, vec3(0.0));
    col = col / (1.0 + 0.12 * col);
    col = mix(col * mix(vec3(1.0), shadowTint * 1.25, 0.16), col * mix(vec3(1.0), highlightTint * 1.10, 0.14), smoothstep(0.18, 0.78, lum));

    // Gentle optical corner vignette (no global center darkening so subjects stay clear)
    vec2 cp = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;
    float vig = smoothstep(0.48, 1.42, length(cp));
    float centerBand = exp(-pow((uv.y - 0.52) * 3.8, 2.0));
    col *= (1.0 - 0.18 * vig) * (1.0 - 0.07 * centerBand);

    // Whisper-fine 24fps film texture + TPDF dither (zero artificial dust specks)
    float g = (hash12(floor(fragCoord * 0.9) + vec2(float(qFrame % 512) * 37.0, 19.0)) - 0.5) * 0.005;
    col = max(col + vec3(g), vec3(0.0));
    col = linearToSrgb(tonemapAgX(col * 1.32)) + ditherTPDF(fragCoord, qFrame);
    fragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
}
