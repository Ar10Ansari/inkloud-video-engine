// Stochastically Jittered Volumetric Twilight Clouds & Distant Atmospheric Glow (GLSL ES 3.00)
// Eliminates horizontal voxel slices via per-pixel temporal dithering along ray steps

float cloudDensityField(vec3 p, float mode) {
    float h = (p.y - 1.15) / 1.95;
    if (h < 0.0 || h > 1.0) return 0.0;
    float profile = smoothstep(0.0, 0.22, h) * (1.0 - smoothstep(0.42, 1.0, h));
    vec3 q = p * 0.44 + vec3(iTime * 0.05, 0.0, -iTime * 0.22);
    float n = 0.5 + 0.5 * fbm(q, 4, 2.04, 0.5);
    float cov = mix(0.45, 0.52, mode);
    return saturate((n * profile - (1.0 - cov)) / cov) * 4.6;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float bass = clamp(iMouse.x, 0.0, 1.0);
    float mode = clamp(iMouse.z, 0.0, 1.0); // 0 = dusty blue/rose twilight, 1 = deep storm ember

    vec3 sunDir = normalize(mix(vec3(0.42, 0.22, -0.88), vec3(-0.55, 0.24, 0.45), mode));
    vec3 sunCol = mix(vec3(2.1, 1.45, 1.25), vec3(1.45, 0.25, 0.14), mode) * (1.0 + 0.25 * bass);

    vec3 ro = vec3(0.0, 0.45, 0.0);
    vec3 rd = cameraRay(cameraMatrix(ro, ro + normalize(vec3(0.08 * sin(iTime * 0.14), 0.22, -1.0)), 0.0), uv, 1.55);

    float skyH = smoothstep(-0.12, 0.78, rd.y);
    vec3 col = mix(mix(vec3(0.08, 0.06, 0.11), vec3(0.008, 0.014, 0.032), skyH),
                   mix(vec3(0.11, 0.015, 0.018), vec3(0.005, 0.004, 0.010), skyH), mode);
    col += sunCol * sunDisk(rd, sunDir, 0.022, 0.014) * 0.55;

    if (rd.y > 0.05) {
        float t0 = (1.15 - ro.y) / rd.y;
        float t1 = min((3.10 - ro.y) / rd.y, 16.5);
        if (t1 > t0) {
            const int STEPS = 36;
            float dt = (t1 - t0) / float(STEPS);
            float jitter = hash12(fragCoord + vec2(float(iFrame % 128) * 19.3, 7.1));
            float t = t0 + dt * jitter;
            float mu = dot(rd, sunDir);
            float phase = 3.6 * PI * phaseDualHG(mu, 0.62, -0.22, 0.72);
            vec3 rad = vec3(0.0);
            vec3 trans = vec3(1.0);

            for (int i = 0; i < STEPS; i++) {
                vec3 p = ro + rd * t;
                float sig = cloudDensityField(p, mode);
                if (sig > 0.003) {
                    float depth = cloudDensityField(p + sunDir * 0.22, mode) * 0.22 + cloudDensityField(p + sunDir * 0.65, mode) * 0.42;
                    vec3 direct = sunCol * phase * mix(exp(-depth), beerPowder(depth), 0.5 - 0.5 * mu);
                    vec3 amb = mix(vec3(0.04, 0.06, 0.10), vec3(0.06, 0.012, 0.016), mode);
                    volumeStep(rad, trans, vec3(sig * 0.85), sig * (direct + amb), dt);
                    if (trans.r < 0.02) break;
                }
                t += dt;
            }
            float mistFade = smoothstep(0.05, 0.18, rd.y);
            col = mix(col, col * trans + rad, mistFade);
        }
    }

    col = tonemapAgX(col * 0.98);
    col = linearToSrgb(col) + ditherTPDF(fragCoord, iFrame);
    fragColor = vec4(col, 1.0);
}
