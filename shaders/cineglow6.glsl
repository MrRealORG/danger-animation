// Danger Animation v6.0 • CineGlow 6.0 Anamorphic Cinema & Film Halation Shader (GLSL 330)
#version 330
uniform sampler2D uHdr;
uniform sampler2D uDepth;
uniform vec2 uResolution;
uniform float uTime;
uniform float uHalation;
uniform float uFlare;
uniform float uMist;
uniform vec3 uFlareTint;
uniform vec3 uMistColor;
out vec4 fragColor;

float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }

void main() {
    vec2 uv = gl_FragCoord.xy / uResolution;
    vec3 col = texture(uHdr, uv).rgb;
    float z = texture(uDepth, uv).r;

    // 1. Depth-aware aerial mist
    float far = pow(clamp((z - 4.0) / 36.0, 0.0, 1.0), 1.35);
    float mw = clamp(far * mix(0.75, 1.25, uv.y) * uMist * 0.55, 0.0, 0.65);
    col = mix(col, uMistColor, mw);

    // 2. Physical 35mm red-amber halation & horizontal anamorphic streak
    vec3 hal = vec3(0.0);
    vec3 streak = vec3(0.0);
    vec2 px = 1.0 / uResolution;
    for (int i = -6; i <= 6; i++) {
        float w = exp(-float(i * i) * 0.08);
        vec3 s = texture(uHdr, uv + vec2(float(i) * px.x * 4.0, 0.0)).rgb;
        float b = max(0.0, luma(s) - 1.05);
        streak += s * (b / max(luma(s), 1e-4)) * w;
        hal += vec3(1.35, 0.30, 0.06) * b * w;
    }
    col += (hal / 9.0) * uHalation * 0.42 + (streak / 9.0) * uFlareTint * uFlare * 0.55;
    fragColor = vec4(max(col, 0.0), 1.0);
}
