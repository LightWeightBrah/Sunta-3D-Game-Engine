#shader vertex

// One piece of a Weapon Trail: the ribbon between two records of the blade (its base and tip then and a moment later)
// The square's corner says which point it is: x = base (-) or tip (+), y = the older (-) or the newer (+) record
layout (location = 0) in vec3 aPos;

uniform mat4  viewProjection;
uniform vec3  olderBase;
uniform vec3  olderTip;
uniform vec3  newerBase;
uniform vec3  newerTip;
uniform float olderLife;
uniform float newerLife;

out float alongBlade;
out float life;
out float eyeDistance;

void main()
{
	bool isTip   = aPos.x > 0.0;
	bool isNewer = aPos.y > 0.0;

	vec3 worldPosition = isNewer ? (isTip ? newerTip : newerBase) : (isTip ? olderTip : olderBase);
	gl_Position = viewProjection * vec4(worldPosition, 1.0);
	eyeDistance = gl_Position.w;

	alongBlade = isTip ? 1.0 : 0.0;
	life       = isNewer ? newerLife : olderLife;
}

#shader fragment

uniform vec3 color;
// Drawn into the glow picture of pixel art (PostProcessing::BeginGlow): it has no depth, so the scene's is read here
uniform bool      isGlowLayer;
uniform sampler2D sceneDepth;

in float alongBlade;
in float life;
in float eyeDistance;

out vec4 FragColor;

void main()
{
	// Brightest towards the tip (it moves fastest), fading with age; added to the picture (additive blending)
	float strength = life * life * mix(0.15, 1.0, alongBlade);
	// Gone close to the camera: a ribbon swept through the lens would be a flat sheet over the screen (the visual
	// review of 2026-12-15 saw a third of the screen washed lavender by a spin)
	strength *= smoothstep(0.8, 2.0, eyeDistance);

	if (strength <= 0.0)
		discard;

	if (isGlowLayer)
	{
		if (gl_FragCoord.z > texelFetch(sceneDepth, ivec2(gl_FragCoord.xy), 0).r)
			discard;
		// (added with its alpha: rgb sums color * strength^2, alpha strength^2 - the color is rgb / alpha)
		FragColor = vec4(color * strength, strength);
		return;
	}

	FragColor = vec4(color, strength);
}
