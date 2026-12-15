#shader vertex

// The birds of a Flock, all drawn at once (instancing): each one's place and size, yaw, how much it flies, its wing
// phase and its body's pitch. The wings (the vertices farther than 'wingRoot' from the middle) fold against the body
// while it sits and beat around its long axis in flight
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aNormal;
layout (location = 2) in vec2 aTexCoord;
layout (location = 3) in vec4 iPlaceSize;
layout (location = 4) in vec4 iYawFlightPhasePitch;

uniform mat4  viewProjection;
uniform float time;
uniform float wingRoot;

out vec3 worldPosition;
out vec3 normal;
out vec2 texCoord;

vec3 TurnX(vec3 v, float angle)
{
	float c = cos(angle), s = sin(angle);
	return vec3(v.x, c * v.y - s * v.z, s * v.y + c * v.z);
}

vec3 TurnY(vec3 v, float angle)
{
	float c = cos(angle), s = sin(angle);
	return vec3(c * v.x + s * v.z, v.y, -s * v.x + c * v.z);
}

vec3 TurnZ(vec3 v, float angle)
{
	float c = cos(angle), s = sin(angle);
	return vec3(c * v.x - s * v.y, s * v.x + c * v.y, v.z);
}

void main()
{
	float yaw    = iYawFlightPhasePitch.x;
	float flight = iYawFlightPhasePitch.y;
	float phase  = iYawFlightPhasePitch.z;
	float pitch  = iYawFlightPhasePitch.w;

	vec3 local = aPos;
	vec3 n     = aNormal;
	float out_ = abs(local.x) - wingRoot;
	if (out_ > 0.0)
	{
		float side = sign(local.x);
		// Folded: the wing pulled in along the body and down over its back
		float folded = 1.0 - flight;
		local.x = side * (wingRoot + out_ * mix(1.0, 0.12, folded));
		local.z -= out_ * 0.6 * folded;
		// Beating: around the body's long axis, a quick downstroke and a slower upstroke
		float beat = sin(time * 13.0 + phase);
		beat = beat > 0.0 ? beat : beat * 0.7;
		float angle = side * flight * (0.25 + 0.85 * beat);
		vec3 shoulder = vec3(side * wingRoot, local.y, 0.0);
		local = shoulder + TurnZ(local - shoulder, angle);
		n = TurnZ(n, angle);
	}
	// The body's pitch around its middle, then its yaw
	vec3 pivot = vec3(0.0, 0.14, 0.0);
	local = pivot + TurnX(local - pivot, -pitch);
	n = TurnX(n, -pitch);
	local = TurnY(local * iPlaceSize.w, yaw);
	n = TurnY(n, yaw);

	worldPosition = iPlaceSize.xyz + local;
	normal        = n;
	texCoord      = aTexCoord;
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

in vec3 worldPosition;
in vec3 normal;
in vec2 texCoord;

out vec4 FragColor;

void main()
{
	vec3 baseColor = (hasDiffuseMap ? texture(diffuseMap, texCoord).rgb : vec3(0.1)) * tint;
	vec3 n = normalize(normal);
	float sun = abs(dot(n, -normalize(lightDirection)));
	// A cold sheen on the feathers where they turn from the camera (crows are blue-black, not grey)
	vec3 toEye = normalize(cameraPosition - worldPosition);
	float rim = pow(1.0 - abs(dot(n, toEye)), 3.0);
	vec3 result = baseColor * (lightAmbient * 1.3 + lightDiffuse * (0.3 + 0.7 * sun)) + vec3(0.05, 0.05, 0.1) * rim;
	float visibility = exp(-pow(fogDensity * length(cameraPosition - worldPosition), 2.0));
	FragColor = vec4(mix(fogColor, result, clamp(visibility, 0.0, 1.0)), 1.0);
}
