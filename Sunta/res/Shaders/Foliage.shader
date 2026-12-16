#shader vertex

// The copies of a Foliage, all drawn at once (instancing): each one's place and size, its turn, tint and sway phase.
// The wind bends a copy more the higher a vertex stands (its roots stay in the ground)
//
// The field look ('isFieldLook', see FoliageComponent and AIContext/autonomy/GRASS_STUDY.md): the wind runs in waves
// over the world (two drifting noises at diverging angles multiplied, so the pattern never repeats), the sway can step
// at a low frame rate with each copy at its own moment, characters part the grass around them, a few copies are
// taller accents
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aNormal;
layout (location = 2) in vec2 aTexCoord;
layout (location = 3) in vec4 iPlaceSize;
layout (location = 4) in vec4 iTurnTintPhase;

uniform mat4  viewProjection;
uniform float time;
uniform float sway;
uniform float swaySpeed;

uniform bool  isFieldLook;
uniform vec4  wind;          // xy: where it blows (on the ground's x, z), z: waves' size (m), w: their speed (m/s)
uniform float swayFrameRate;
uniform float accentChance;
uniform float bladeHeight;
uniform int   pusherCount;
uniform vec4  pushers[8];
uniform float pushRadius;
uniform int   cutCount;
uniform vec4  cuts[24];       // x, z, radius, how far it has grown back (0..1)
uniform float cutGround[24];
uniform float cutHeight;

out vec3  worldPosition;
out vec3  normal;
out vec2  texCoord;
out float tintFactor;
out float heightPart;
out float accent;
out vec2  rootPlace;
out float gust;

float Hash(vec2 p)
{
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

// Smooth value noise, 0..1
float Noise(vec2 p)
{
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(Hash(i), Hash(i + vec2(1.0, 0.0)), u.x), mix(Hash(i + vec2(0.0, 1.0)), Hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

vec2 Turn(vec2 v, float angle)
{
	float c = cos(angle), s = sin(angle);
	return vec2(c * v.x - s * v.y, s * v.x + c * v.y);
}

void main()
{
	float c = cos(iTurnTintPhase.x);
	float s = sin(iTurnTintPhase.x);
	float own = iTurnTintPhase.w;
	accent = (isFieldLook && own < accentChance) ? 1.0 : 0.0;
	vec3 local = aPos * iPlaceSize.w;
	local.y *= 1.0 + accent * 0.35;
	vec3 turned = vec3(c * local.x + s * local.z, local.y, -s * local.x + c * local.z);

	float height = max(aPos.y, 0.0);
	float phase  = iTurnTintPhase.z;
	vec2  root   = iPlaceSize.xz;
	gust = 0.0;

	if (isFieldLook)
	{
		// The time of this copy: stepped at 'swayFrameRate' pictures a second, each copy at its own moment
		float t = time;
		if (swayFrameRate > 0.0)
		{
			float frame = 1.0 / swayFrameRate;
			float shift = own * frame;
			t = floor((time + shift) / frame) * frame - shift;
		}
		vec2  along  = normalize(wind.xy);
		float size   = max(wind.z, 0.5);
		vec2  dirA   = Turn(along, 0.35);
		vec2  dirB   = Turn(along, -0.35);
		float waveA  = Noise(root / size - dirA * t * wind.w / size);
		float waveB  = Noise(root / (size * 0.7071) - dirB * t * wind.w * 3.14159 * 0.37 / size + 17.0);
		gust = clamp(waveA * waveB * 2.6 - 0.15, 0.0, 1.0);
		float rest    = 0.25;
		float flutter = sin(t * swaySpeed * 2.3 + phase) * 0.18;
		vec2  bend = along * (rest + gust * 1.6 + flutter) + Turn(along, 1.5708) * flutter * 0.5;
		float lift = height / max(bladeHeight, 0.01);
		turned.xz += bend * sway * lift * lift * iPlaceSize.w * 2.0;
		// The tips dip a little as they bend (a blade doesn't stretch)
		turned.y  -= gust * sway * lift * lift * iPlaceSize.w * 0.8;

		// Characters part the grass: pushed away from each one near it, pressed down under its feet
		for (int i = 0; i < pusherCount; ++i)
		{
			vec3  at   = pushers[i].xyz;
			if (abs(at.y - iPlaceSize.y) > 1.5)
				continue;
			vec2  away = root - at.xz;
			float d    = length(away);
			float mask = 1.0 - clamp(d / max(pushRadius, 0.01), 0.0, 1.0);
			mask = mask * mask;
			if (mask <= 0.0)
				continue;
			vec2 out2 = d > 0.001 ? away / d : vec2(1.0, 0.0);
			turned.xz += out2 * mask * local.y * 0.9;
			turned.y  -= mask * local.y * 0.45;
		}
	}
	else
	{
		// The wind: a slow gust over the field plus a quick flutter of each copy, bending by the height squared
		float wave    = sin(time * swaySpeed * 0.6 + iPlaceSize.x * 0.08 + iPlaceSize.z * 0.05);
		float flutter = sin(time * swaySpeed * 2.3 + phase) * 0.35;
		vec2 bend = vec2(wave + flutter, 0.4 * sin(time * swaySpeed * 1.3 + phase * 1.7)) * sway * height * height * iPlaceSize.w;
		turned.xz += bend;
	}

	// Mown by a blade: short stubble, growing back (the last part of the time: the cut copies grow at once in a few
	// steps, each at its own moment)
	for (int i = 0; i < cutCount; ++i)
	{
		vec2 off = root - cuts[i].xy;
		float r = cuts[i].z * (0.75 + 0.5 * fract(own * 7.31 + float(i) * 0.37));
		if (dot(off, off) > r * r || abs(iPlaceSize.y - cutGround[i]) > 1.0)
			continue;
		float back = clamp((cuts[i].w - 0.6 - own * 0.3) / 0.1, 0.0, 1.0);
		back = floor(back * 3.0) / 3.0;
		float keep = mix(cutHeight, 1.0, back);
		vec2 standing = vec2(c * local.x + s * local.z, -s * local.x + c * local.z);
		turned.y  *= keep;
		turned.xz  = standing + (turned.xz - standing) * keep * keep;
	}

	worldPosition = iPlaceSize.xyz + turned;
	normal        = isFieldLook ? vec3(0.0, 1.0, 0.0)
	                            : vec3(c * aNormal.x + s * aNormal.z, aNormal.y, -s * aNormal.x + c * aNormal.z);
	texCoord      = aTexCoord;
	tintFactor    = iTurnTintPhase.y;
	heightPart    = clamp(height / max(bladeHeight, 0.01), 0.0, 1.0);
	rootPlace     = root;
	gl_Position   = viewProjection * vec4(worldPosition, 1.0);
}

#shader fragment

uniform sampler2D diffuseMap;
uniform bool      hasDiffuseMap;
uniform vec3      tint;

uniform vec3  lightDirection;
uniform vec3  lightAmbient;
uniform vec3  lightDiffuse;
uniform vec3  cameraPosition;
uniform vec3  fogColor;
uniform float fogDensity;

uniform bool  isFieldLook;
uniform vec3  rootColor;
uniform vec3  tipColor;
uniform float pictureInfluence;
uniform vec3  patchColor;
uniform float patchSize;
uniform float patchStrength;
uniform vec3  accentColor;

uniform bool      hasShadows;
uniform sampler2D shadowMap;
uniform mat4      lightSpaceMatrix;
uniform float     shadowStrength;
uniform vec4      cloudShadow;
uniform float     cloudTime;

in vec3  worldPosition;
in vec3  normal;
in vec2  texCoord;
in float tintFactor;
in float heightPart;
in float accent;
in vec2  rootPlace;
in float gust;

out vec4 FragColor;

float Hash(vec2 p)
{
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float Noise(vec2 p)
{
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(Hash(i), Hash(i + vec2(1.0, 0.0)), u.x), mix(Hash(i + vec2(0.0, 1.0)), Hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

// 1 = in the sun, less = in a shadow (the shadow map of the first directional light, as Lit.shader)
float SunVisibility()
{
	if (!hasShadows)
		return 1.0 - cloudShadow.x * smoothstep(0.48, 0.62, Noise((worldPosition.xz - cloudShadow.zw * cloudTime) / cloudShadow.y) * 0.65
			+ Noise((worldPosition.xz - cloudShadow.zw * cloudTime) / cloudShadow.y * 2.3 + 7.1) * 0.35);
	vec4 lightSpace = lightSpaceMatrix * vec4(worldPosition + vec3(0.0, 0.05, 0.0), 1.0);
	vec3 at = lightSpace.xyz / lightSpace.w * 0.5 + 0.5;
	if (at.z > 1.0)
		at.z = 0.0;
	vec2 texel = 1.0 / vec2(textureSize(shadowMap, 0));
	float shadow = 0.0;
	for (int x = -1; x <= 1; ++x)
		for (int y = -1; y <= 1; ++y)
			shadow += (at.z - 0.0008 > texture(shadowMap, at.xy + vec2(x, y) * texel).r) ? 1.0 : 0.0;
	shadow /= 9.0;
	vec2 fromCenter = abs(at.xy * 2.0 - 1.0);
	shadow *= 1.0 - smoothstep(0.8, 1.0, max(fromCenter.x, fromCenter.y));
	float sunlit = 1.0 - shadow * shadowStrength;
	// The drifting clouds (the same as Lit.shader's CloudLight: grass and ground darken together)
	if (cloudShadow.x > 0.0)
	{
		vec2 cloudAt = (worldPosition.xz - cloudShadow.zw * cloudTime) / cloudShadow.y;
		float cover = Noise(cloudAt) * 0.65 + Noise(cloudAt * 2.3 + 7.1) * 0.35;
		sunlit *= 1.0 - cloudShadow.x * smoothstep(0.48, 0.62, cover);
	}
	return sunlit;
}

void main()
{
	vec4 picture = hasDiffuseMap ? texture(diffuseMap, texCoord) : vec4(0.4, 0.4, 0.3, 1.0);
	// The cut-out of a card: what is transparent in the picture isn't there
	if (picture.a < 0.45)
		discard;

	vec3 result;
	if (isFieldLook)
	{
		// Root (the ground's color) to tip, a little of the picture's own light and shade; patches over the world
		float up = heightPart * heightPart * (3.0 - 2.0 * heightPart);
		vec3 base = mix(rootColor, tipColor, up);
		float patches = Noise(rootPlace / max(patchSize, 0.5));
		patches = smoothstep(0.45, 0.62, patches) * patchStrength;
		base = mix(base, mix(rootColor, patchColor, up), patches);
		base = mix(base, accentColor, accent * up);
		float shade = dot(picture.rgb, vec3(0.299, 0.587, 0.114)) / max(dot(tint, vec3(0.333)), 0.05);
		base *= mix(1.0, clamp(shade * 2.2, 0.55, 1.3), pictureInfluence);
		base *= tint * tintFactor;
		// The tops of the waves catch the light
		base *= 1.0 + gust * up * 0.18;

		// Lit as the ground: one sun, its shadows; two bands with a short soft step between them (toon)
		float sun = max(dot(vec3(0.0, 1.0, 0.0), -normalize(lightDirection)), 0.0) * SunVisibility();
		sun = smoothstep(0.2, 0.32, sun) * 0.75 + sun * 0.25;
		result = base * (lightAmbient + lightDiffuse * sun);
	}
	else
	{
		vec3 baseColor = picture.rgb * tint * tintFactor;
		// Thin blades: lit from both sides, a little light through them (they never go black)
		float facing = abs(dot(normalize(normal), normalize(-lightDirection)));
		result = baseColor * (lightAmbient * 1.2 + lightDiffuse * (0.35 + 0.65 * facing));
	}

	float visibility = exp(-pow(fogDensity * length(cameraPosition - worldPosition), 2.0));
	result = mix(fogColor, result, clamp(visibility, 0.0, 1.0));
	FragColor = vec4(result, 1.0);
}
