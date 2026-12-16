#shader vertex

// Marks on the ground (GroundMarksSystem; iNormalPool.w the kind: 0 a splash, 1 a pool, 2 a boot's print, 3 a hoof's): a square laid on the ground's slope, turned to the way the mark was thrown,
// stretched along it, a little above the ground and pulled towards the camera in depth so the ground never covers it
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec4 iPlaceSize;
layout (location = 2) in vec4 iYawSeedStretchFade;
layout (location = 3) in vec4 iNormalPool;

uniform mat4 viewProjection;

out vec2  local;
out vec3  worldPosition;
out vec3  normal;
flat out float seed;
flat out float stretch;
flat out float fade;
flat out float isPool;

void main()
{
	vec3 up = normalize(iNormalPool.xyz);
	float yaw = iYawSeedStretchFade.x;
	vec3 along = vec3(cos(yaw), 0.0, sin(yaw));
	along = normalize(along - up * dot(along, up));
	vec3 across = cross(up, along);
	stretch = iYawSeedStretchFade.z;
	float size = iPlaceSize.w;
	vec3 offset = along * aPos.x * size * stretch + across * aPos.z * size;
	worldPosition = iPlaceSize.xyz + up * 0.025 + offset;
	local   = aPos.xz;
	normal  = up;
	seed    = iYawSeedStretchFade.y;
	fade    = iYawSeedStretchFade.w;
	isPool  = iNormalPool.w;
	gl_Position = viewProjection * vec4(worldPosition, 1.0);
	gl_Position.z -= 0.0004 * gl_Position.w;
}

#shader fragment

uniform vec3  markColor;
uniform vec3  innerColor;
uniform vec3  lightDirection;
uniform vec3  lightAmbient;
uniform vec3  lightDiffuse;
uniform vec3  cameraPosition;
uniform vec3  fogColor;
uniform float fogDensity;

in vec2  local;
in vec3  worldPosition;
in vec3  normal;
flat in float seed;
flat in float stretch;
flat in float fade;
flat in float isPool;

out vec4 FragColor;

float Hash(float n) { return fract(sin(n * 127.1 + seed * 311.7) * 43758.5453); }

void main()
{
	// x runs along the throw (-1 behind .. 1 ahead), y across; in the square's own measure (stretch undone)
	vec2 p = local;
	// A footprint: a sole pressed into the earth - a broad toe ahead, a narrower heel behind, the waist between them
	// shallower; darker where it is pressed deepest
	if (isPool > 1.5)
	{
		float print;
		if (isPool > 2.5)
		{
			// A hoof: round, the wall pressed deepest, a notch at the heel
			float d = length(p) / 0.95;
			bool notch = p.x < -0.35 && abs(p.y) < 0.24;
			// (inside: 0 where pressed deepest, at the wall; more towards the middle)
			print = (d < 1.0 && !notch) ? abs(d - 0.72) * 1.2 : 2.0;
		}
		else
		{
			float toe  = length(vec2((p.x - 0.38) / 0.62, p.y / 0.92));
			float heel = length(vec2((p.x + 0.62) / 0.36, p.y / 0.74));
			float waist = abs(p.y) < 0.55 && p.x > -0.62 && p.x < 0.0 ? 0.9 : 2.0;
			print = min(min(toe, heel), waist);
		}
		if (print > 1.0)
			discard;
		if (Hash(floor(local.x * 10.0) * 31.0 + floor(local.y * 10.0)) > fade)
			discard;
		float pressed = 1.0 - print;
		vec3 printColor = mix(markColor, innerColor, smoothstep(0.1, 0.6, pressed));
		float sunlight = max(dot(normalize(normal), -normalize(lightDirection)), 0.0);
		vec3 shaded = printColor * (lightAmbient * 1.2 + lightDiffuse * (0.25 + 0.5 * sunlight));
		float seen = exp(-pow(fogDensity * length(cameraPosition - worldPosition), 2.0));
		FragColor = vec4(mix(fogColor, shaded, clamp(seen, 0.0, 1.0)), 1.0);
		return;
	}
	float angle = atan(p.y, p.x);
	float s = seed * 6.2831853;
	// The body of the mark: a blob whose edge wobbles; a splash sits behind the middle, thinning ahead
	bool pool = isPool > 0.5 && isPool < 1.5;
	vec2 body = pool ? p : vec2((p.x + 0.25) * 1.15, p.y * mix(1.0, 1.0 + 0.45 * max(p.x, 0.0), 1.0));
	float edge = 0.55 + 0.11 * sin(angle * 3.0 + s) + 0.07 * sin(angle * 7.0 + s * 2.3) + 0.04 * sin(angle * 13.0 + s * 4.1);
	if (pool)
		edge += 0.18;
	float d = length(body);
	bool inside = d < edge;
	float depth = 1.0 - d / max(edge, 0.001);

	// A splash: drops flung ahead along the throw, smaller the farther they flew
	if (!pool && !inside)
	{
		for (int i = 0; i < 7; ++i)
		{
			float fi = float(i);
			float reach = 0.35 + 0.6 * Hash(fi);
			vec2 center = vec2(reach, (Hash(fi + 10.0) - 0.5) * 0.7 * reach);
			float radius = mix(0.13, 0.04, reach) * (0.7 + 0.6 * Hash(fi + 20.0));
			if (length(p - center) < radius)
			{
				inside = true;
				depth = 0.0;
				break;
			}
		}
	}
	if (!inside)
		discard;

	// Fading away: whole pixels go, in a scattered order (no blending: the pixel art keeps hard edges)
	if (Hash(floor(local.x * 24.0) * 31.0 + floor(local.y * 24.0)) > fade)
		discard;

	vec3 baseColor = mix(markColor, innerColor, smoothstep(0.25, 0.7, depth));
	float sun = max(dot(normalize(normal), -normalize(lightDirection)), 0.0);
	vec3 lit = baseColor * (lightAmbient * 1.2 + lightDiffuse * (0.25 + 0.5 * sun));
	// A wet glint toward the light, on fresh pools only
	vec3 toEye = normalize(cameraPosition - worldPosition);
	vec3 halfway = normalize(toEye - normalize(lightDirection));
	lit += vec3(0.25, 0.08, 0.08) * pow(max(dot(normalize(normal), halfway), 0.0), 60.0) * depth * fade;
	float visibility = exp(-pow(fogDensity * length(cameraPosition - worldPosition), 2.0));
	FragColor = vec4(mix(fogColor, lit, clamp(visibility, 0.0, 1.0)), 1.0);
}
