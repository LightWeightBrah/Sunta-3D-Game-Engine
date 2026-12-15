#shader vertex

layout (location = 0) in vec3 aPos;

out vec2 TexCoord;

void main()
{
	TexCoord    = aPos.xy * 0.5 + 0.5;
	gl_Position = vec4(aPos.xy, 0.0, 1.0);
}

#shader fragment

// The last step (see PostProcessing and learnopengl.com: HDR): the scene in floating point colors plus the blurred glow,
// brought back into the 0..1 the screen can show
// Exposure scales the brightness first, then the ACES filmic curve (Krzysztof Narkowicz's fit) maps any brightness
// into 0..1: dark and middle tones stay almost as they are, very bright ones bend smoothly towards white
// instead of being cut off (a fire up close keeps its shape and color)

in  vec2 TexCoord;
out vec4 FragColor;

uniform sampler2D scene;
uniform sampler2D bloom;
uniform bool      hasBloom;
uniform float     bloomIntensity;
uniform float     exposure;
uniform float     impact;     // 0..1: the impact frame of a heavy blow (see PostProcessing::Kick)

// Pixel art made of 3D (see EnvironmentComponent): the picture is read in blocks of 'pixelSize' screen pixels, its
// colors brought to 'paletteLevels' per channel through a 4x4 Bayer pattern, edges inked from the depth
uniform float     pixelSize;
uniform float     paletteLevels;
uniform float     ditherStrength;
uniform float     outlineStrength;
uniform vec3      outlineColor;
uniform float     outlineFog;          // the scene's fog density: ink fades into the haze as the things do
uniform vec4      depthFromProjection; // xy: the projection's [2][2] and [3][2]
uniform sampler2D sceneDepth;

// The painted look and the grade of the colors (see EnvironmentComponent)
uniform int   paintRadius;
uniform float saturation;
uniform float contrast;
uniform vec3  colorTint;
uniform float vignette;

// The finish of a full resolution picture (see EnvironmentComponent)
uniform bool  antiAliasing;
uniform float ambientOcclusion;
uniform float occlusionRadius;
uniform float pixelsPerMeter;
uniform float lightShafts;
uniform vec3  lightOnScreen;
uniform vec3  lightShaftColor;
uniform float sharpen;
uniform float filmGrain;
uniform float grainSeed;

float MetersAt(vec2 coordinate)
{
	float ndc = texture(sceneDepth, coordinate).r * 2.0 - 1.0;
	return depthFromProjection.y / (ndc + depthFromProjection.x);
}

float Bayer4(vec2 cell)
{
	int x = int(mod(cell.x, 4.0));
	int y = int(mod(cell.y, 4.0));
	int index = x + y * 4;
	// the 4x4 ordered dither matrix, 0..15
	int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
	return (float(m[index]) + 0.5) / 16.0;
}

vec3 SceneWithGlow(vec2 coordinate)
{
	vec3 color = texture(scene, coordinate).rgb;
	if (hasBloom)
		color += texture(bloom, coordinate).rgb * bloomIntensity;
	return color;
}

// The whole block's average (a 4 x 4 grid of filtered reads, each blending 2 x 2 screen pixels) instead of the one
// screen pixel in its middle: when the camera moves, a thin bright edge sliding through a block brightens it a little
// instead of turning it on and off, so the big pixels stop flickering
vec3 BlockAverage(vec2 blockCorner, float size, vec2 texel)
{
	vec3 sum = vec3(0.0);
	for (int y = 0; y < 4; y++)
		for (int x = 0; x < 4; x++)
			sum += SceneWithGlow((blockCorner + (vec2(x, y) + 0.5) * size * 0.25) * texel);
	return sum / 16.0;
}

// Kuwahara filter: of the four squares around the point (each 'paintRadius' pixels wide) the one with the least
// change of color gives its mean - flat strokes of paint with sharp edges where the colors change
vec3 Painted(vec2 coordinate, vec2 texel)
{
	vec3  bestMean     = vec3(0.0);
	float bestVariance = 1e20;
	for (int quadrant = 0; quadrant < 4; quadrant++)
	{
		vec2 direction = vec2(quadrant == 1 || quadrant == 3 ? 1.0 : -1.0, quadrant >= 2 ? 1.0 : -1.0);
		vec3 sum = vec3(0.0), sumOfSquares = vec3(0.0);
		float count = 0.0;
		for (int y = 0; y <= 8; y++)
		{
			if (y > paintRadius) break;
			for (int x = 0; x <= 8; x++)
			{
				if (x > paintRadius) break;
				vec3 c = SceneWithGlow(coordinate + direction * vec2(float(x), float(y)) * texel);
				// (in the tone mapped range: a fire's huge values would win every square otherwise)
				c = c / (1.0 + c);
				sum += c; sumOfSquares += c * c; count += 1.0;
			}
		}
		vec3  mean     = sum / count;
		vec3  spread   = abs(sumOfSquares / count - mean * mean);
		float variance = spread.r + spread.g + spread.b;
		if (variance < bestVariance) { bestVariance = variance; bestMean = mean; }
	}
	return bestMean / max(vec3(1.0) - bestMean, vec3(0.001));
}

vec3 ToneMapACES(vec3 color)
{
	const float a = 2.51;
	const float b = 0.03;
	const float c = 2.43;
	const float d = 0.59;
	const float e = 0.14;
	return clamp((color * (a * color + b)) / (color * (c * color + d) + e), 0.0, 1.0);
}

// ========== The finish of a full resolution picture ==========

vec3 MappedAt(vec2 coordinate)
{
	return ToneMapACES(SceneWithGlow(coordinate) * exposure);
}

float Luma(vec3 color) { return dot(color, vec3(0.299, 0.587, 0.114)); }

// A per pixel number 0..1 that looks random (interleaved gradient noise, Jimenez): turns the few samples of a pixel
// differently from its neighbours', so their pattern doesn't show
float PixelNoise()
{
	return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
}

// FXAA (Timothy Lottes, the compact form): along an edge of contrast the pixel is blended with the pixels along the
// edge, never across it; flat areas and fine texture (little contrast) are left sharp
vec3 Fxaa(vec2 coordinate, vec2 texel, vec3 middle)
{
	float lumaM  = Luma(middle);
	float lumaNW = Luma(MappedAt(coordinate + vec2(-1.0, -1.0) * texel));
	float lumaNE = Luma(MappedAt(coordinate + vec2( 1.0, -1.0) * texel));
	float lumaSW = Luma(MappedAt(coordinate + vec2(-1.0,  1.0) * texel));
	float lumaSE = Luma(MappedAt(coordinate + vec2( 1.0,  1.0) * texel));
	float lumaMin = min(lumaM, min(min(lumaNW, lumaNE), min(lumaSW, lumaSE)));
	float lumaMax = max(lumaM, max(max(lumaNW, lumaNE), max(lumaSW, lumaSE)));
	if (lumaMax - lumaMin < max(0.0312, lumaMax * 0.125))
		return middle;

	vec2 direction = vec2(-((lumaNW + lumaNE) - (lumaSW + lumaSE)), (lumaNW + lumaSW) - (lumaNE + lumaSE));
	float reduce   = max((lumaNW + lumaNE + lumaSW + lumaSE) * 0.25 * (1.0 / 8.0), 1.0 / 128.0);
	float scale    = 1.0 / (min(abs(direction.x), abs(direction.y)) + reduce);
	direction = clamp(direction * scale, vec2(-8.0), vec2(8.0)) * texel;

	vec3 nearPair = 0.5 * (MappedAt(coordinate + direction * (1.0 / 3.0 - 0.5)) + MappedAt(coordinate + direction * (2.0 / 3.0 - 0.5)));
	vec3 farPair  = nearPair * 0.5 + 0.25 * (MappedAt(coordinate - direction * 0.5) + MappedAt(coordinate + direction * 0.5));
	float lumaFar = Luma(farPair);
	return (lumaFar < lumaMin || lumaFar > lumaMax) ? nearPair : farPair;
}

// Ambient occlusion from the depth alone: pairs of samples on opposite sides of the pixel; where both lie nearer than
// the flat surface through them would (a crease, the foot of a wall, the ground under a figure) the pixel is in a
// hollow and gets less of the sky's light. 1/depth is linear across a flat surface on the screen, so a floor seen at
// a grazing angle stays unshadowed
float Occlusion(vec2 coordinate, vec2 screenSize)
{
	if (texture(sceneDepth, coordinate).r >= 0.99999)
		return 1.0;
	float here   = MetersAt(coordinate);
	float radius = clamp(occlusionRadius * pixelsPerMeter / max(here, 0.05), 2.0, 64.0);
	float turn   = PixelNoise() * 6.2831853;
	float hidden = 0.0;
	const int Pairs = 6;
	for (int i = 0; i < Pairs; i++)
	{
		float angle    = turn + float(i) * (3.14159265 / float(Pairs));
		float reach    = radius * (0.35 + 0.65 * fract(float(i) * 0.618034 + PixelNoise()));
		vec2  offset   = vec2(cos(angle), sin(angle)) * reach / screenSize;
		float first    = MetersAt(coordinate + offset);
		float second   = MetersAt(coordinate - offset);
		float surface  = 2.0 / (1.0 / max(first, 0.01) + 1.0 / max(second, 0.01));
		float depth    = here - surface;
		// (deeper than the reach: something far in front of it, a pillar before a wall - no shadow from that)
		float inRange  = 1.0 - smoothstep(occlusionRadius * 1.5, occlusionRadius * 3.0, depth);
		hidden += smoothstep(here * 0.004 + 0.01, here * 0.03 + 0.12, depth) * inRange;
	}
	return clamp(1.0 - ambientOcclusion * 0.6 * hidden / float(Pairs), 0.25, 1.0);
}

// The rays of the light through gaps: from the pixel towards the light on the screen, how much bright sky lies there
float SkyAt(vec2 coordinate)
{
	if (texture(sceneDepth, coordinate).r < 0.99999)
		return 0.0;
	return min(Luma(SceneWithGlow(coordinate)), 2.0);
}

vec3 Shafts(vec2 coordinate, vec2 screenSize)
{
	if (lightOnScreen.z <= 0.01)
		return vec3(0.0);
	vec2  toLight = lightOnScreen.xy - coordinate;
	const int Steps = 28;
	vec2  stride  = toLight * (0.9 / float(Steps));
	vec2  at      = coordinate + stride * PixelNoise();
	float sum     = 0.0;
	float weight  = 1.0;
	for (int i = 0; i < Steps; i++)
	{
		sum    += SkyAt(at) * weight;
		weight *= 0.95;
		at     += stride;
	}
	float aspect  = screenSize.x / screenSize.y;
	float falloff = lightOnScreen.z * (1.0 - smoothstep(0.1, 1.3, length(toLight * vec2(aspect, 1.0))));
	return lightShaftColor * (sum / float(Steps)) * falloff * lightShafts * 0.5;
}

void main()
{
	vec3 color;

	// One pixel of the picture covers pixelSize x pixelSize of the screen: every screen pixel reads its block's middle
	vec2 screenSize = vec2(textureSize(scene, 0));
	vec2 block      = floor(TexCoord * screenSize / max(pixelSize, 1.0));
	vec2 sampleAt   = pixelSize > 1.0 ? (block + 0.5) * max(pixelSize, 1.0) / screenSize : TexCoord;

	if (impact > 0.001)
	{
		// Blurred out from the middle of the screen, red and blue pulled apart towards the edges
		vec2  fromMiddle = TexCoord - vec2(0.5);
		float edge       = dot(fromMiddle, fromMiddle) * 4.0;
		vec2  split      = fromMiddle * impact * 0.025 * (0.3 + edge);
		vec3  sum        = vec3(0.0);
		const int Samples = 8;
		for (int i = 0; i < Samples; i++)
		{
			vec2 step = fromMiddle * impact * 0.06 * float(i) / float(Samples);
			vec2 at   = sampleAt - step;
			sum += vec3(SceneWithGlow(at + split).r, SceneWithGlow(at).g, SceneWithGlow(at - split).b);
		}
		color = sum / float(Samples);
	}
	else
	{
		if (paintRadius > 0)
			color = Painted(sampleAt, 1.0 / screenSize);
		else if (pixelSize > 1.0)
			color = BlockAverage(block * pixelSize, pixelSize, 1.0 / screenSize);
		else
			color = SceneWithGlow(sampleAt);
	}

	vec3 mapped = ToneMapACES(color * exposure * (1.0 + impact * 0.35));

	// The finish of a full resolution picture: smooth edges, crisp textures, shadowed creases, rays of light, grain
	bool isFullResolution = pixelSize <= 1.0 && paintRadius <= 0 && impact <= 0.001;
	if (isFullResolution)
	{
		vec2 texel = 1.0 / screenSize;
		if (antiAliasing)
			mapped = Fxaa(TexCoord, texel, mapped);
		if (sharpen > 0.0)
		{
			vec3 around = 0.25 * (MappedAt(TexCoord + vec2(texel.x, 0.0)) + MappedAt(TexCoord - vec2(texel.x, 0.0))
			                    + MappedAt(TexCoord + vec2(0.0, texel.y)) + MappedAt(TexCoord - vec2(0.0, texel.y)));
			mapped = clamp(mapped + (mapped - around) * sharpen * 0.6, 0.0, 1.0);
		}
		if (ambientOcclusion > 0.0)
			mapped *= Occlusion(TexCoord, screenSize);
		if (lightShafts > 0.0)
			mapped = clamp(mapped + Shafts(TexCoord, screenSize), 0.0, 1.0);
	}

	// A punch of contrast and a darker rim while it lasts
	mapped = mix(mapped, smoothstep(0.0, 1.0, mapped), impact * 0.8);
	vec2 rim = TexCoord - vec2(0.5);
	mapped *= 1.0 - impact * 0.5 * smoothstep(0.15, 0.55, dot(rim, rim) * 2.0);

	// The grade: tint, saturation around the gray of each color, contrast around the middle, darker corners
	mapped *= colorTint;
	float gray = dot(mapped, vec3(0.2126, 0.7152, 0.0722));
	mapped = clamp(mix(vec3(gray), mapped, saturation), 0.0, 1.0);
	mapped = clamp((mapped - 0.5) * contrast + 0.5, 0.0, 1.0);
	vec2 corner = TexCoord - vec2(0.5);
	mapped *= 1.0 - vignette * smoothstep(0.2, 0.75, length(corner) * 1.4);

	// Ink on the edges: where a neighbouring block is clearly farther away, this block is the outline of a thing
	if (outlineStrength > 0.0)
	{
		vec2  step   = max(pixelSize, 1.0) / screenSize;
		float here   = MetersAt(sampleAt);
		float behind = max(max(MetersAt(sampleAt + vec2(step.x, 0.0)), MetersAt(sampleAt - vec2(step.x, 0.0))),
		                   max(MetersAt(sampleAt + vec2(0.0, step.y)), MetersAt(sampleAt - vec2(0.0, step.y))));
		float edge   = smoothstep(0.06, 0.16, (behind - here) / max(here, 0.001));
		// (a mountain half lost in the fog gets half the ink: no hard lines drawn over the haze)
		edge *= exp(-pow(outlineFog * here, 2.0));
		mapped = mix(mapped, outlineColor, edge * outlineStrength);
	}

	// Few colors: each channel brought to paletteLevels steps, the step chosen by the dither pattern of its block
	if (paletteLevels > 1.0)
	{
		float steps     = paletteLevels - 1.0;
		float threshold = (Bayer4(block) - 0.5) * ditherStrength;
		mapped = clamp(floor(mapped * steps + 0.5 + threshold) / steps, 0.0, 1.0);
	}

	if (filmGrain > 0.0)
	{
		float grain = fract(sin(dot(gl_FragCoord.xy + grainSeed * 37.0, vec2(12.9898, 78.233))) * 43758.5453);
		mapped = clamp(mapped + (grain - 0.5) * filmGrain * 0.06, 0.0, 1.0);
	}

	FragColor = vec4(mapped, 1.0);
}
