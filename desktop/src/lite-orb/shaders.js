export const fragment = `#version 300 es
precision highp float;

in vec2 vPosition;
uniform float uTime;
uniform float uEnergy;
uniform float uStopped;
uniform vec3 uPalette[4];
out vec4 fragColor;

// A fixed grain layer keeps fine detail still while the colour moves underneath.
float grain(vec2 pixel) {
    vec3 p = fract(pixel.xyx * 0.1031);
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z) - 0.5;
}

void main() {
    // Keep the projected circle fixed. Only the material inside it moves.
    const float depth = 4.0;
    float t = uTime;
    vec3 ray = normalize(vec3(vPosition * 0.275, -1.0));
    float r = length(ray.xy) * depth;
    float edge = fwidth(r) * 0.5;
    float alpha = 1.0 - smoothstep(1.0 - edge, 1.0 + edge, r);
    if (alpha == 0.0) {
        fragColor = vec4(0.0);
        return;
    }

    // Ray/sphere intersection. A soft pressure wave travels from the nearest
    // point towards the rim, slightly bending the pigment and its lighting.
    float z = sqrt(max(0.0, 1.0 - r * r));
    vec3 p = vec3(0.0, 0.0, depth) + ray * (-depth * ray.z - z);
    float lift = 0.0;
    float slope = 0.0;
    if (uEnergy > 0.0) {
        float beat = 12.5 * t + 0.45 * sin(2.1 * t);
        float strength = uEnergy * (0.64 + 0.36 * sin(2.24 * t + sin(t)));
        float wave = beat - 5.6 * (1.0 - z);
        lift = 0.006 * strength * z * z * sin(wave);
        slope = 0.025 * strength * z * cos(wave) + 2.0 * lift;
    }
    vec3 surface = normalize(p + vec3(p.xy * slope, 0.0));
    vec3 q = p * vec3(2.8, 2.4, 2.7) + vec3(0.0, 0.0, 3.0 * lift);
    q += 0.68 * sin(q.yzx * 1.15 + vec3(t * 0.68, t * 0.48, -t * 0.55));
    q += 0.31 * sin(q.zxy * 1.68 + vec3(-t * 0.78, t * 0.54, t * 0.89));
    vec3 flow = sin(q.zxy * 1.32 + vec3(t * 0.48, -t * 0.51, t * 0.36));
    vec3 n = normalize(surface + flow * (0.14 + 0.12 * uEnergy));
    vec3 inner = normalize(surface + 0.27 * sin(q.yzx * 1.46 - 0.90 * t));

    float body = smoothstep(-0.63, 0.64, 0.49 * n.y + 0.41 * sin(q.y - q.x * 0.9 - t * 0.62) + 0.31 * flow.y);
    float tint = smoothstep(-0.31, 0.99, sin(q.x + q.y * 0.68 - 0.55 * t));
    vec3 colour = mix(uPalette[0], uPalette[1], body);
    colour = mix(colour, uPalette[3], tint * (0.46 + body * 0.54));

    // A broad area light falls across the front. The opposite side catches
    // reflected light around a deeper, independently moving pool of shadow.
    float key = pow(max(0.0, dot(n, normalize(vec3(0.44, 0.11, 0.89)))), 6.0);
    float bounce = pow(max(0.0, dot(inner, normalize(vec3(-0.91, 0.44, 0.28)))), 8.0);
    float shade = pow(max(0.0, dot(inner, normalize(vec3(-0.34, -0.32, 0.89)))), 7.0);
    float light = 0.93 * key + 0.88 * bounce + 0.12 * body;
    colour = mix(colour, uPalette[2], smoothstep(0.02, 1.08, light));
    colour = pow(colour, vec3(1.20 + 0.22 * shade));
    colour *= 1.12 + 0.06 * n.y - 0.46 * shade;
    colour *= 0.76 + 0.24 * smoothstep(0.04, 0.51, z);
    colour = mix(colour, vec3(1.0, 0.97, 0.92), 0.51 * light * light);
    float rim = smoothstep(0.62, 1.0, -0.55 * p.x - 0.84 * p.y + 0.15 * flow.z);
    colour += uPalette[2] * rim * 0.66 * (1.0 - smoothstep(0.0, 0.52, z));
    colour = mix(colour, vec3(dot(colour, vec3(0.22, 0.7, 0.08))), 0.72 * uStopped);
    colour += grain(gl_FragCoord.xy) * 0.102;
    fragColor = vec4(clamp(colour, 0.0, 1.0) * alpha, alpha);
}
`;
