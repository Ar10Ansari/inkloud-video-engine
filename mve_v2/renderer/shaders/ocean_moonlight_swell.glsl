// Moonlight Swelling Ocean Horizon with Analytic Normals & Fresnel Sky Reflection (GLSL ES 3.00)

float waveHeight(vec2 p, float t) {
    float h = 0.0;
    h += 0.20 * sin(p.x * 0.62 + t * 0.85 + p.y * 0.35);
    h += 0.12 * sin(p.x * -0.45 + p.y * 0.92 - t * 1.15);
    h += 0.09 * fbm(p * 0.52 + vec2(t * 0.18, -t * 0.24), 4);
    return h;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (2.0 * fragCoord - iResolution.xy) / iResolution.y;
    float t = iTime;
    float bass = clamp(iMouse.x, 0.0, 1.0);

    vec3 ro = vec3(0.0, 2.25 + 0.10 * sin(t * 0.5), -t * 0.7);
    vec3 rd = cameraRay(cameraMatrix(ro, ro + vec3(0.0, -0.18, -5.0), 0.0), uv, 1.70);
    vec3 moonDir = normalize(vec3(0.06 * sin(t * 0.1), 0.16, -0.98));

    float skyH = smoothstep(-0.08, 0.65, rd.y);
    vec3 skyCol = mix(vec3(0.045, 0.075, 0.125), vec3(0.004, 0.008, 0.022), skyH);
    skyCol += vec3(0.95, 0.84, 0.72) * sunDisk(rd, moonDir, 0.024, 0.008) * 1.6;
    skyCol += vec3(0.16, 0.10, 0.07) * exp(-abs(rd.y) * 9.5);

    if (rd.y >= -0.005) {
        vec3 outC = linearToSrgb(tonemapAgX(skyCol)) + ditherTPDF(fragCoord, iFrame);
        fragColor = vec4(outC, 1.0);
        return;
    }

    float dist = clamp((0.0 - ro.y) / rd.y, 0.5, 95.0);
    vec3 p = ro + rd * dist;
    float eps = max(0.015, dist * 0.0025);
    float hc = waveHeight(p.xz, t);
    vec3 n = normalize(vec3(hc - waveHeight(p.xz + vec2(eps, 0.0), t), eps, hc - waveHeight(p.xz + vec2(0.0, eps), t)));

    float NoV = max(dot(n, -rd), 0.02);
    vec3 F = fresnelSchlick(NoV, vec3(0.025));
    vec3 reflDir = reflect(rd, n);
    vec3 reflSky = mix(vec3(0.045, 0.075, 0.125), vec3(0.004, 0.008, 0.022), smoothstep(0.0, 0.6, reflDir.y));
    vec3 spec = specularGGX(n, -rd, moonDir, 0.09, vec3(0.03)) * vec3(1.6, 1.45, 1.28) * (1.0 + 0.3 * bass);

    vec3 waterBody = vec3(0.005, 0.018, 0.028);
    vec3 col = mix(waterBody, reflSky, F.r) + spec;
    float mist = heightFog(ro, rd, dist, 0.014, 0.25);
    col = mix(col, skyCol, clamp(mist, 0.0, 0.92));

    col = tonemapAgX(col);
    col = linearToSrgb(col) + ditherTPDF(fragCoord, iFrame);
    fragColor = vec4(col, 1.0);
}
