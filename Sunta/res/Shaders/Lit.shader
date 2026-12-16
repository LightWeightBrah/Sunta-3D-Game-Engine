#shader vertex

layout (location = 0) in  vec3  aPos;
layout (location = 1) in  vec3  aNormal;
layout (location = 2) in  vec2  aTexCoord;

layout (location = 3) in ivec4  aBoneIDs;
layout (location = 4) in  vec4  aWeights;
layout (location = 5) in  vec3  aExpressionOffset;

out			vec3	FragPos;
out			vec3	Normal;
out			vec2	TexCoord;
// Where on the body (as modelled, before the bones move it): the patches of a stain stay where they landed
out			vec3	BodyPos;

uniform		mat4	model;
uniform		mat4	view;
uniform		mat4	projection;

const int MAX_BONES = 200;
uniform mat4 bones[MAX_BONES];
uniform bool hasAnimations;
// How far the expression shape is put on (0 = the face as modelled)
uniform float expressionWeight;
// Above 0 while the model's aura is drawn: the copy pushed out along its normals by this much (meters)
uniform float auraInflate;
// The wind bending cloth (see ModelComponent::windSway): xyz meters at the bottom of the stretch (world), w 1 when on;
// the stretch: its top and length up the model as made, the clock and the model's own beat
uniform vec4 modelSway;
uniform vec4 modelSwayRange;

void main()
{
	vec4 localPosition = vec4(aPos + aExpressionOffset * expressionWeight, 1.0);
	vec3 localNormal   = aNormal;

	if(hasAnimations)
    {
		mat4 boneTransform = bones[aBoneIDs[0]] * aWeights[0];
		boneTransform     += bones[aBoneIDs[1]] * aWeights[1];
		boneTransform     += bones[aBoneIDs[2]] * aWeights[2];
		boneTransform     += bones[aBoneIDs[3]] * aWeights[3];

		localPosition = boneTransform       * localPosition;
		localNormal   = mat3(boneTransform) * localNormal;
    }

	if(auraInflate > 0.0)
		localPosition.xyz += normalize(localNormal) * auraInflate;

	vec4 worldPosition = model * localPosition;
	if(modelSway.w > 0.0)
	{
		float below = modelSwayRange.x - aPos.y;
		if(below > 0.0 && below < modelSwayRange.y)
		{
			// More the lower it hangs; a wave running down the cloth, and a flutter across the wind
			float hang  = pow(below / modelSwayRange.y, 1.4);
			float clock = modelSwayRange.z * 2.2 + modelSwayRange.w;
			float swell = 0.6 + 0.4 * sin(clock - below * 2.6);
			vec3  across = vec3(-modelSway.z, 0.0, modelSway.x) * 0.35 * sin(clock * 1.7 - below * 4.1 + aPos.x * 3.0);
			worldPosition.xyz += (modelSway.xyz * swell + across) * hang;
			// (lifted a little as it blows out: the cloth doesn't stretch)
			worldPosition.y += length(modelSway.xyz) * hang * hang * 0.35;
		}
	}
	gl_Position = projection * view * worldPosition;
	FragPos		= vec3(worldPosition);
	Normal		= mat3(transpose(inverse(model))) * localNormal;
	TexCoord	= aTexCoord;
	BodyPos		= aPos;
}

#shader fragment

struct Material
{
	vec3  ambientColor;
	vec3  diffuseColor;
	vec3  specularColor;
	float shininess;

    bool  useAlphaCutout;

	// A model's own light (glowing cracks, embers, red-hot metal): added after lighting, so it shines in the dark
	bool  hasEmissiveMap;

	// 0..1: clear crystal or ice (see CalculateCrystal)
	float crystal;
};

struct LightColor
{
	vec3 ambientIntensity;
	vec3 diffuseIntensity;
	vec3 specularIntensity;
};

struct Attenuation
{
	float constant;
	float linear;
	float quadratic;
};

struct DirectionalLight
{
	vec3 direction;

	LightColor color;
};

struct PointLight
{
	vec3 position;

	LightColor  color;
	Attenuation attenuation;
};

struct SpotLight
{
	vec3 position;
	vec3 spotlightDirection;

	float innerCutOffAngle;
	float outerCutOffAngle;

	LightColor  color;
	Attenuation attenuation;
};


in			vec3				FragPos;
in			vec3				Normal;
in			vec2				TexCoord;

out			vec4				FragColor;

uniform		Material			material;
uniform		vec3				viewerPosition;

#define 	MAX_DIRECTIONAL_LIGHTS 4
#define 	MAX_POINT_LIGHTS 32
#define 	MAX_SPOT_LIGHTS 16

uniform		DirectionalLight	directionalLights[MAX_DIRECTIONAL_LIGHTS];
uniform		PointLight		 	pointLights[MAX_POINT_LIGHTS];
uniform		SpotLight		 	spotLights[MAX_SPOT_LIGHTS];

uniform 	int 				directionalLightsCount; 
uniform 	int 				pointLightsCount; 
uniform 	int 				spotLightsCount; 

//uniform		sampler2D		texture_diffuse1;    // old texture on top of texture and for models
//uniform		sampler2D		texture_specular1;   // old texture on top of texture and for models

uniform		sampler2D			materialDiffuseMap1;
uniform		sampler2D			materialSpecularMap1;
uniform		sampler2D			materialEmissiveMap1;

// How strongly the emissive map shines (0 = off), set per model by its Model component
uniform		float				emissiveStrength;

// A model darkened to a silhouette (1 = black) and light it gives off all over (see ModelComponent)
uniform		float				modelDarkness;
uniform		float				modelFogAmount;     // 1 = the scene's fog as over everything, less = scenery showing through
uniform		float				modelScreenDoor;    // 0 = solid, 1 = gone: pixels left out in a 4x4 ordered pattern
uniform		float				modelScreenDoorCell; // one cell of it in screen pixels (a pixel-art block)
uniform		vec3				modelGlow;
uniform		vec3				modelRimGlow;		// light along the outline only
uniform		vec3				modelFillLight;
uniform		vec4				modelStain;			// blood on the body: color, how much of it (see Stained)
in			vec3				BodyPos;		// light from the camera's side on its colors (a figure against the sun)
uniform		vec3				modelAura;			// the color of the aura while it is drawn (see auraInflate)
uniform		float				auraInflate;

// Distance fog (exponential squared, see learnopengl.com): the farther, the more of the fog's color. Density 0 = none
uniform		vec3				fogColor;
uniform		float				fogDensity;

// The shadows of the first directional light (see ShadowRenderer and learnopengl.com: Shadow Mapping)
// The shadow map keeps, for every point of a square around the camera, how far from the light the nearest surface is
uniform		bool				hasShadows;
uniform		sampler2D			shadowMap;
uniform		mat4				lightSpaceMatrix;
uniform		float				shadowStrength;		// 0 = no darkening, 1 = only the ambient light is left
uniform		float				shadowNormalOffset;	// meters along the normal before the map is read (no self-shadowing)
uniform		int					shadowSoftness;		// PCF radius in pixels of the map: 1 = 3x3 samples

// Cloud shadows (see EnvironmentComponent::cloudShadow): x how much, y a cloud's size (m), zw its drift (m/s)
uniform		vec4				cloudShadow;
uniform		float				cloudTime;

float CalculateShadowVisibility(vec3 normal);
float CloudLight(vec3 worldPosition);
vec3 CalculateDirectionalLights(DirectionalLight light, vec3 normal, 			  vec3 viewerDirection, float lightVisibility);
vec3 CalculatePointLights(      PointLight       light, vec3 normal, vec3 fragPos, vec3 viewerDirection);
vec3 CalculateSpotLights(       SpotLight        light, vec3 normal, vec3 fragPos, vec3 viewerDirection);
// What is behind a see-through part (see Renderer::DrawModel, Scene::Render): a copy of the scene drawn so far
uniform sampler2D sceneCopy;
uniform bool      hasSceneCopy;
uniform vec4      sceneCopySize;  // xy: its size in pixels
uniform mat4      view;

vec3 CalculateCrystal(vec3 lit, vec3 normal, vec3 viewerDirection);

// Texture detail for a pixel art look (EnvironmentComponent::textureBlur, textureDetail): the texture read 'x' mip levels
// softer, and its small shapes brought 'y' of the way from its local average color (two mip levels coarser). Fine
// blotches that would cross a palette step and crawl as the camera turns are gone, the big shapes stay
uniform vec3 textureDetail;
uniform bool hasAnimations;

float StainHash(vec3 p)
{
	p = fract(p * 0.3183099f + 0.1f);
	p *= 17.0f;
	return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float StainNoise(vec3 p)
{
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0f - 2.0f * f);
	return mix(mix(mix(StainHash(i), StainHash(i + vec3(1, 0, 0)), f.x), mix(StainHash(i + vec3(0, 1, 0)), StainHash(i + vec3(1, 1, 0)), f.x), f.y),
	           mix(mix(StainHash(i + vec3(0, 0, 1)), StainHash(i + vec3(1, 0, 1)), f.x), mix(StainHash(i + vec3(0, 1, 1)), StainHash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

// The model's colors with its stain (modelStain: color, how much of the body): patches that grow from a few spots
// over more of the body as the amount rises, darker where they are thick
vec3 Stained(vec3 color)
{
	if (modelStain.w <= 0.0f)
		return color;
	float n = StainNoise(BodyPos * 7.0f) * 0.65f + StainNoise(BodyPos * 19.0f) * 0.35f;
	float cover = modelStain.w * 0.62f;
	if (n > cover)
		return color;
	float thick = clamp((cover - n) * 6.0f, 0.0f, 1.0f);
	return mix(color * 0.55f + modelStain.rgb * 0.45f, modelStain.rgb * 0.6f, thick);
}

vec3 DiffuseColor()
{
	vec3 detail = texture(materialDiffuseMap1, TexCoord, textureDetail.x).rgb;
	if (textureDetail.y >= 0.999f)
		return Stained(detail);
	vec3 local = texture(materialDiffuseMap1, TexCoord, textureDetail.x + 2.0f).rgb;
	return Stained(local + (detail - local) * textureDetail.y);
}

void main()
{
	// vec4 tex1 = texture(texture_diffuse1, TexCoord);
	// vec4 tex2 = texture(texture_specular1, TexCoord);
	// vec4 combined = mix(tex1, tex2, tex2.a);
	// vec3 baseColor = combined.rgb;
	// vec3 baseColor = texture(texture_diffuse1, TexCoord).rgb;

	float textureAlpha = texture(materialDiffuseMap1, TexCoord).a;

	if(material.useAlphaCutout && textureAlpha < 0.1f)
		discard;

	// A body between the camera and the player is seen through: a share of its pixels left out in a fine ordered
	// pattern (Bayer 4x4), so what is behind shows with no sorting of transparent surfaces
	// Near the camera (textureDetail.z meters, see EnvironmentComponent::nearCameraFade) a thing is seen through, more
	// the nearer: the same pattern as a body before the lens
	float screenDoor = modelScreenDoor;
	if(textureDetail.z > 0.0 && !hasAnimations) // (not a character: the king close before the lens stays whole)
		screenDoor = max(screenDoor, 0.85 * (1.0 - smoothstep(textureDetail.z * 0.35, textureDetail.z, length(viewerPosition - FragPos))));
	if(screenDoor > 0.0)
	{
		const float bayer[16] = float[16](0.0, 8.0, 2.0, 10.0, 12.0, 4.0, 14.0, 6.0, 3.0, 11.0, 1.0, 9.0, 15.0, 7.0, 13.0, 5.0);
		ivec2 cell = ivec2(gl_FragCoord.xy / max(modelScreenDoorCell, 1.0)) % 4;
		if((bayer[cell.y * 4 + cell.x] + 0.5) / 16.0 < screenDoor)
			discard;
	}

	vec3 normalVector 	 = normalize(Normal);
	vec3 viewerDirection = normalize(viewerPosition - FragPos);

	// The aura (see ModelComponent::aura): light, faint where the copy faces the camera, bright towards its edges and
	// fading out at the very edge - a soft halo beyond the figure's outline
	if(auraInflate > 0.0)
	{
		float facing = abs(dot(normalVector, viewerDirection));
		float halo   = pow(1.0 - facing, 2.6) * smoothstep(0.0, 0.3, facing) * 2.2;
		FragColor = vec4(modelAura * halo, 1.0);
		return;
	}

	vec3 result = vec3(0.0f);

	// Only the first directional light (the moon, the sun) casts shadows
	float shadowVisibility = CalculateShadowVisibility(normalVector) * CloudLight(FragPos);

	for(int i = 0; i < directionalLightsCount; i++)
		result += CalculateDirectionalLights(directionalLights[i], normalVector, viewerDirection, i == 0 ? shadowVisibility : 1.0f);

	for(int i = 0; i < pointLightsCount; i++)
		result += CalculatePointLights(pointLights[i], normalVector, FragPos, viewerDirection);

	for(int i = 0; i < spotLightsCount; i++)
		result += CalculateSpotLights(spotLights[i], normalVector, FragPos, viewerDirection);

	// A fill from the camera's side: soft, never black on what turns away (a backlit figure keeps two or three tones);
	// mostly where the lights left it dark, so a figure in full sun is not washed out
	if(dot(modelFillLight, modelFillLight) > 0.0f)
	{
		vec3  albedo = material.diffuseColor * DiffuseColor();
		float lit    = clamp(dot(result, vec3(0.3333f)) / max(dot(albedo, vec3(0.3333f)), 0.02f), 0.0f, 1.0f);
		result += modelFillLight * albedo * (0.35f + 0.65f * clamp(dot(normalVector, viewerDirection), 0.0f, 1.0f)) * (1.0f - 0.75f * lit);
	}

	if(material.crystal > 0.0f)
		result = mix(result, CalculateCrystal(result, normalVector, viewerDirection), material.crystal);

	if(material.hasEmissiveMap)
		result += texture(materialEmissiveMap1, TexCoord).rgb * emissiveStrength;

	float distanceToViewer = length(viewerPosition - FragPos);
	float visibility       = exp(-pow(fogDensity * distanceToViewer, 2.0));
	result = mix(fogColor, result, mix(1.0, clamp(visibility, 0.0, 1.0), clamp(modelFogAmount, 0.0, 1.0)));

	// After the fog: a silhouette is black however far it stands, an aura shines through the haze
	result = result * (1.0f - clamp(modelDarkness, 0.0f, 1.0f)) + modelGlow;
	float rim = 1.0f - clamp(dot(normalVector, viewerDirection), 0.0f, 1.0f);
	result += modelRimGlow * (pow(rim, 3.0f) * 0.9f + pow(rim, 8.0f) * 2.5f);

	FragColor = vec4(result, 1.0f);

}

// 1 = in the light, less = in a shadow. Each point is moved into the light's view (lightSpaceMatrix) and its depth there
// compared with the map: farther than what the map keeps = something nearer to the light hides it. The neighbouring
// pixels of the map are compared too and averaged, so the shadow's edge is soft (PCF: percentage-closer filtering)
float CalculateShadowVisibility(vec3 normal)
{
	if(!hasShadows || directionalLightsCount == 0)
		return 1.0f;

	vec4 lightSpacePosition = lightSpaceMatrix * vec4(FragPos + normal * shadowNormalOffset, 1.0f);
	vec3 mapCoords = lightSpacePosition.xyz / lightSpacePosition.w * 0.5f + 0.5f;

	// Beyond the far end of the light's view nothing is shadowed
	if(mapCoords.z > 1.0f)
		return 1.0f;

	const float depthBias = 0.0003f;
	vec2 texelSize = 1.0f / vec2(textureSize(shadowMap, 0));

	float shadow  = 0.0f;
	int   samples = 0;

	for(int x = -shadowSoftness; x <= shadowSoftness; x++)
	{
		for(int y = -shadowSoftness; y <= shadowSoftness; y++)
		{
			float nearestDepth = texture(shadowMap, mapCoords.xy + vec2(x, y) * texelSize).r;
			shadow  += (mapCoords.z - depthBias > nearestDepth) ? 1.0f : 0.0f;
			samples += 1;
		}
	}

	shadow /= float(samples);

	// The shadows fade out at the edge of the square around the camera instead of ending on a line
	vec2  fromCenter = abs(mapCoords.xy * 2.0f - 1.0f);
	float edgeFade   = smoothstep(0.8f, 1.0f, max(fromCenter.x, fromCenter.y));
	shadow *= 1.0f - edgeFade;

	return 1.0f - shadow * shadowStrength;
}

float CloudHash(vec2 p)
{
	return fract(sin(dot(p, vec2(127.1f, 311.7f))) * 43758.5453f);
}

float CloudNoise(vec2 p)
{
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0f - 2.0f * f);
	return mix(mix(CloudHash(i), CloudHash(i + vec2(1.0f, 0.0f)), u.x),
	           mix(CloudHash(i + vec2(0.0f, 1.0f)), CloudHash(i + vec2(1.0f, 1.0f)), u.x), u.y);
}

// 1 = open sky above this point, less = under a drifting cloud (two octaves of noise, soft edges)
float CloudLight(vec3 worldPosition)
{
	if (cloudShadow.x <= 0.0f)
		return 1.0f;
	vec2 at = (worldPosition.xz - cloudShadow.zw * cloudTime) / cloudShadow.y;
	float cover = CloudNoise(at) * 0.65f + CloudNoise(at * 2.3f + 7.1f) * 0.35f;
	return 1.0f - cloudShadow.x * smoothstep(0.48f, 0.62f, cover);
}

// 'lightVisibility' darkens the light's diffuse and specular part in a shadow (the ambient part stays)
vec3 CalculateDirectionalLights(DirectionalLight light, vec3 normal, vec3 viewerDirection, float lightVisibility)
{
	vec3 lightDirection   = normalize(-light.direction);
	float dotProductAngle = max(dot(normal, lightDirection), 0.0f);

	vec3 reflectDirection = normalize(reflect(-lightDirection, normal));
	float spec            = pow(max(dot(viewerDirection, reflectDirection), 0.0f), material.shininess);

	vec3 ambient  = light.color.ambientIntensity                     * material.ambientColor  * DiffuseColor();
	vec3 diffuse  = light.color.diffuseIntensity  * (dotProductAngle * material.diffuseColor  * DiffuseColor());
	vec3 specular = light.color.specularIntensity * (spec 		     * material.specularColor * vec3(texture(materialSpecularMap1, TexCoord)).rgb);

	return ambient + (diffuse + specular) * lightVisibility;
}

vec3 CalculatePointLights(PointLight light, vec3 normal, vec3 fragPos, vec3 viewerDirection)
{
	vec3 lightDirection   = normalize(light.position - fragPos);
	float dotProductAngle = max(dot(normal, lightDirection), 0.0f);

	vec3 reflectDirection = reflect(-lightDirection, normal);
	float spec            = pow(max(dot(viewerDirection, reflectDirection), 0.0f), material.shininess);

	// attenuation
	float distance    = length(light.position - fragPos);
	float attenuation = 1.0f / (light.attenuation.constant + light.attenuation.linear * distance + light.attenuation.quadratic * (distance * distance));

	vec3 ambient  = light.color.ambientIntensity                     * material.ambientColor  * DiffuseColor();
	vec3 diffuse  = light.color.diffuseIntensity  * (dotProductAngle * material.diffuseColor  * DiffuseColor());
	vec3 specular = light.color.specularIntensity * (spec 		     * material.specularColor * vec3(texture(materialSpecularMap1, TexCoord)).rgb);

	return (ambient + diffuse + specular) * attenuation;
}

vec3 CalculateSpotLights(SpotLight light, vec3 normal, vec3 fragPos, vec3 viewerDirection)
{
	vec3 lightDirection   = normalize(light.position - fragPos);
	float dotProductAngle = max(dot(normal, lightDirection), 0.0f);

	vec3 reflectDirection = reflect(-lightDirection, normal);
	float spec            = pow(max(dot(viewerDirection, reflectDirection), 0.0f), material.shininess);

	// attenuation
	float distance    = length(light.position - fragPos);
	float attenuation = 1.0f / (light.attenuation.constant + light.attenuation.linear * distance + light.attenuation.quadratic * (distance * distance));

	// spotLights
	float theta     = dot(lightDirection, normalize(-light.spotlightDirection));
	float epsilon   = light.innerCutOffAngle - light.outerCutOffAngle;
	float intensity = clamp((theta - light.outerCutOffAngle) / epsilon, 0.0f, 1.0f);

	vec3 ambient  = light.color.ambientIntensity                     * material.ambientColor  * DiffuseColor();
	vec3 diffuse  = light.color.diffuseIntensity  * (dotProductAngle * material.diffuseColor  * DiffuseColor());
	vec3 specular = light.color.specularIntensity * (spec 		     * material.specularColor * vec3(texture(materialSpecularMap1, TexCoord)).rgb);

	return (ambient + diffuse + specular) * attenuation * intensity;
}

// Clear crystal or ice without a map of the surroundings: seen straight on it lets through the color of the air
// behind it (the fog's), tinted a little by its own color; seen sideways it mirrors a bright sky above and the dark
// ground below (Fresnel); bands of light caught inside slide over it as it turns (what refraction looks like), and the
// lights glint on it sharply
vec3 CalculateCrystal(vec3 lit, vec3 normal, vec3 viewerDirection)
{
	vec3  baseColor = DiffuseColor();
	float facing    = clamp(dot(normal, viewerDirection), 0.0f, 1.0f);
	float fresnel   = 0.08f + 0.92f * pow(1.0f - facing, 2.5f);

	vec3 reflected = reflect(-viewerDirection, normal);
	vec3 sky       = vec3(1.0f, 0.97f, 0.9f);
	// (a warm gray ground, not black: mirrored nearly black, the parts turned down read as holes in the crystal)
	vec3 ground    = vec3(0.21f, 0.19f, 0.16f);
	vec3 mirrored  = mix(ground, sky, smoothstep(-0.35f, 0.75f, reflected.y));

	// (the air's color half gray: a warm or cold fog doesn't paint the crystal, mixed with its edges it turned violet)
	vec3 air     = mix(fogColor, vec3(dot(fogColor, vec3(0.333f))), 0.5f);
	// (a milky body of its own under the clear surface: crystal of oil, not a mirror of chrome)
	vec3 through = air * 1.2f + vec3(0.2f, 0.17f, 0.11f) + baseColor * 0.15f + lit * 0.12f;

	// With the scene behind it at hand it is truly clear: what is behind shows through, bent by the surface (more
	// where it turns away, as a thick edge of glass does), split a little into colors like a prism, tinted by its
	// own color and a breath of milk
	if(hasSceneCopy)
	{
		vec3  viewNormal = normalize(mat3(view) * normal);
		vec2  screen     = gl_FragCoord.xy / max(sceneCopySize.xy, vec2(1.0f));
		vec2  bend       = viewNormal.xy * (0.02f + 0.06f * (1.0f - facing));
		vec3  behind;
		behind.r = texture(sceneCopy, clamp(screen - bend * 1.1f, vec2(0.001f), vec2(0.999f))).r;
		behind.g = texture(sceneCopy, clamp(screen - bend,        vec2(0.001f), vec2(0.999f))).g;
		behind.b = texture(sceneCopy, clamp(screen - bend * 0.9f, vec2(0.001f), vec2(0.999f))).b;
		vec3 tint = mix(vec3(1.0f), baseColor, 0.5f);
		// (a body of pinkish milk mixed in: over a dark thing behind it, clear glass alone read as chrome)
		vec3 milk = vec3(0.62f, 0.5f, 0.55f) * (0.6f + 0.4f * dot(lit, vec3(0.333f)));
		through   = mix(behind * tint, milk, 0.42f) + lit * 0.05f;
	}

	float bands = 0.5f + 0.5f * sin(dot(reflected, vec3(9.1f, 6.3f, 7.7f)) + dot(FragPos, vec3(3.3f, 2.1f, 3.9f)));
	bands = pow(bands, 8.0f);

	vec3 glints = vec3(0.0f);
	for(int i = 0; i < directionalLightsCount; i++)
	{
		vec3 toLight = normalize(-directionalLights[i].direction);
		float glint  = pow(max(dot(reflected, toLight), 0.0f), 300.0f);
		glints += directionalLights[i].color.diffuseIntensity * glint * 3.0f;
	}

	// (seen through, it mirrors less: a strong mirror over the scene behind made it chrome)
	float mirrorStrength = hasSceneCopy ? 0.75f : 1.2f;
	return mix(through, mirrored * mirrorStrength, fresnel * (hasSceneCopy ? 0.8f : 1.0f)) + vec3(1.0f, 0.96f, 0.86f) * bands * (hasSceneCopy ? 0.18f : 0.55f) + glints;
}
