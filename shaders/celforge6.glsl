// Danger Animation v6.0 • CelForge 6.0 Stylized Anime & Arcane Painterly Shader (GLSL 330)
#version 330
uniform sampler2D uColor;
uniform sampler2D uDepth;
uniform vec2 uResolution;
uniform int uBands;
uniform float uInk;
uniform float uHatch;
uniform float uRim;
uniform vec3 uWarmLight;
uniform vec3 uCoolShadow;
out vec4 fragColor;

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }

void main() {
    vec2 uv = gl_FragCoord.xy / uResolution;
    vec2 px = 1.0 / uResolution;
    vec3 c = texture(uColor, uv).rgb;
    float l = luma(c);

    // Soft-stepped cel quantization
    float qi = l * float(uBands);
    float fr = smoothstep(0.35, 0.65, fract(qi));
    float ql = (floor(qi) + fr) / float(uBands);
    vec3 cel = clamp(c * clamp((ql + 0.02) / (l + 0.02), 0.35, 1.85), 0.0, 1.0);
    cel *= mix(uCoolShadow, uWarmLight, clamp(ql, 0.0, 1.0));

    // Depth + Luminance Sobel ink outlines
    float zL = 1.0 / max(texture(uDepth, uv - vec2(px.x, 0.0)).r, 0.25);
    float zR = 1.0 / max(texture(uDepth, uv + vec2(px.x, 0.0)).r, 0.25);
    float zU = 1.0 / max(texture(uDepth, uv + vec2(0.0, px.y)).r, 0.25);
    float zD = 1.0 / max(texture(uDepth, uv - vec2(0.0, px.y)).r, 0.25);
    float dz = length(vec2(zR - zL, zU - zD)) * 4.5;
    float outline = clamp((dz - 0.18) * 3.2, 0.0, 1.0) * uInk;

    // Cross-hatch in deep shadows
    vec2 p = gl_FragCoord.xy;
    float hatch = step(0.8, fract((p.x + p.y) / 5.0)) * clamp((0.30 - ql) * 4.0, 0.0, 1.0);
    cel *= 1.0 - hatch * uHatch * 0.45;
    cel += clamp((dz - 0.22) * 2.5, 0.0, 1.0) * vec3(0.85, 0.92, 1.0) * uRim * 0.35;
    fragColor = vec4(mix(cel, vec3(0.02, 0.015, 0.03), outline), 1.0);
}
