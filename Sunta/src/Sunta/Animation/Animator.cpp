#include "Core/SuntaPreCompiled.h"

#include "Animator.h"
#include "Utilities/AssimpUtilities.h"
#include "Core/Log.h"
#include "Utilities/MathUtilities.h"

#include <glm/gtc/matrix_transform.hpp>
#include <glm/gtc/quaternion.hpp>

namespace Sunta
{

namespace
{

// Used when an animation doesn't say how fast it is
constexpr float DefaultTicksPerSecond = 25.0f;

float GetTicksPerSecondOrDefault(const Animation& animation)
{
	return animation.GetTicksPerSecond() != 0.0f ? animation.GetTicksPerSecond() : DefaultTicksPerSecond;
}

// The time of an animation 'deltaTime' seconds later: wrapped around when it loops, held at the end when it doesn't
float AdvanceTime(const Animation& animation, float time, float deltaTime, bool isLooping)
{
	const float duration = animation.GetDuration();
	if (duration <= 0.0f)
		return 0.0f;

	const float advancedTime = time + GetTicksPerSecondOrDefault(animation) * deltaTime;

	return isLooping ? fmod(advancedTime, duration) : glm::min(advancedTime, duration);
}

// 'blend' 0 gives 'from', 1 gives 'to'. Rotations take the short way round
glm::mat4 BlendTransforms(const glm::mat4& from, const glm::mat4& to, float blend)
{
	const TransformParts fromParts = Math::DecomposeTransform(from);
	const TransformParts toParts   = Math::DecomposeTransform(to);

	TransformParts blended;
	blended.position = glm::mix(fromParts.position, toParts.position, blend);
	blended.rotation = glm::normalize(glm::slerp(fromParts.rotation, toParts.rotation, blend));
	blended.scale    = glm::mix(fromParts.scale, toParts.scale, blend);

	return Math::ComposeTransform(blended);
}

}

Animator::Animator(Model* model)
	: currentModel(model), currentTime(0.0f), currentAnimation(nullptr)
{
	finalBoneMatrices.assign(200, glm::mat4(1.0f));

	if (model)
		nodeModelTransforms.assign(model->GetNodeNames().size(), glm::mat4(1.0f));
}
	
void Animator::PlayAnimation(Animation* animation, bool shouldLoop)
{
	currentAnimation  = animation;
	currentTime       = 0.0f;
	isLooping         = shouldLoop;
	previousAnimation = nullptr;
	isFadingFromFrozen = false;
}

void Animator::CrossFadeTo(Animation* animation, float durationSeconds, bool shouldLoop)
{
	if (animation == currentAnimation && isLooping && shouldLoop)
		return;

	if (!currentAnimation || durationSeconds <= 0.0f)
	{
		PlayAnimation(animation, shouldLoop);
		return;
	}

	// Still fading: the new fade starts from the pose shown last frame
	isFadingFromFrozen = previousAnimation != nullptr && !blendedLocals.empty();
	if (isFadingFromFrozen)
		frozenLocals = blendedLocals;

	previousAnimation = currentAnimation;
	previousTime      = currentTime;
	isPreviousLooping = isLooping;
	blendTime         = 0.0f;
	blendDuration     = durationSeconds;

	currentAnimation  = animation;
	currentTime       = 0.0f;
	isLooping         = shouldLoop;
}

float Animator::GetProgress() const
{
	if (!currentAnimation || currentAnimation->GetDuration() <= 0.0f)
		return 0.0f;

	return glm::clamp(currentTime / currentAnimation->GetDuration(), 0.0f, 1.0f);
}

bool Animator::IsFinished() const
{
	return currentAnimation && !isLooping && GetProgress() >= 1.0f;
}

float Animator::GetLayerProgress() const
{
	if (!layerAnimation || layerAnimation->GetDuration() <= 0.0f)
		return 0.0f;

	return glm::clamp(layerTime / layerAnimation->GetDuration(), 0.0f, 1.0f);
}

bool Animator::IsLayerFinished() const
{
	return layerAnimation && !isLayerLooping && GetLayerProgress() >= 1.0f;
}

bool Animator::TryGetNodeModelTransform(unsigned int nodeIndex, glm::mat4& outTransform) const
{
	if (nodeIndex >= nodeModelTransforms.size())
		return false;

	outTransform = nodeModelTransforms[nodeIndex];
	return true;
}

void Animator::AdvanceBlend(float deltaTime)
{
	if (!previousAnimation)
		return;

	blendTime += deltaTime;

	if (blendTime >= blendDuration || previousAnimation->GetDuration() <= 0.0f)
	{
		previousAnimation  = nullptr;
		isFadingFromFrozen = false;
		return;
	}

	// The old animation keeps playing while it fades out (one played once stays on its last frame)
	previousTime = AdvanceTime(*previousAnimation, previousTime, deltaTime, isPreviousLooping);
}

// 0 at the start of the fade, 1 at the end, and eased so it neither starts nor stops abruptly
float Animator::GetBlendFactor() const
{
	const float linear = glm::clamp(blendTime / blendDuration, 0.0f, 1.0f);

	return linear * linear * (3.0f - 2.0f * linear);
}

void Animator::SetLayer(Animation* animation, const std::string& rootNodeName, float fadeSeconds, bool shouldLoop)
{
	// (the same one-shot clip again after it ended - a second drink - starts over: it isn't kept at its end)
	const bool hasEnded = layerAnimation && !isLayerLooping && layerTarget <= 0.0f;
	if (animation != layerAnimation || layerWeight <= 0.0f || hasEnded)
		layerTime = 0.0f;

	layerAnimation   = animation;
	layerRootNode    = rootNodeName;
	isLayerLooping   = shouldLoop;
	layerTarget      = animation ? 1.0f : 0.0f;
	layerFadeSeconds = fadeSeconds;
}

void Animator::ClearLayer(float fadeSeconds)
{
	layerTarget      = 0.0f;
	layerFadeSeconds = fadeSeconds;
}

void Animator::AdvanceLayer(float deltaTime)
{
	if (!layerAnimation)
		return;

	layerTime = AdvanceTime(*layerAnimation, layerTime, deltaTime, isLayerLooping);

	const float step = layerFadeSeconds > 0.0f ? deltaTime / layerFadeSeconds : 1.0f;
	layerWeight = layerTarget > layerWeight ? glm::min(layerWeight + step, layerTarget) : glm::max(layerWeight - step, layerTarget);

	if (layerWeight <= 0.0f && layerTarget <= 0.0f)
		layerAnimation = nullptr;
}

// The bone of the layer's animation as it is right now (or the resting pose of the node when that animation doesn't move it)
glm::mat4 Animator::GetLayerLocalTransform(const AssimpNodeData* node)
{
	Bone* bone = layerAnimation->FindBone(node->name);

	if (!bone)
		return node->transformation;

	bone->Update(layerTime);
	return bone->GetLocalTransform();
}

// The bone of the old animation as it is right now (or the resting pose of the node when that animation doesn't move it)
glm::mat4 Animator::GetPreviousLocalTransform(const AssimpNodeData* node)
{
	Bone* bone = previousAnimation->FindBone(node->name);

	if (!bone)
		return node->transformation;

	bone->Update(previousTime);
	return bone->GetLocalTransform();
}
	
void Animator::UpdateAnimation(float deltaTime)
{
	if (!currentAnimation) 
	    return;
	
	springStep = springs.prefix.empty() ? 0.0f : glm::min(deltaTime, 1.0f / 20.0f);
	windClock += deltaTime;
	currentTime = AdvanceTime(*currentAnimation, currentTime, deltaTime * playbackSpeed, isLooping);

	AdvanceBlend(deltaTime);
	AdvanceLayer(deltaTime);

	CalculatePose();
	if (springStep > 0.0f)
		UpdateSpringColliders();
	springStep = 0.0f;
}

void Animator::CalculatePose()
{
	nodeWalkIndex  = 0;
	hasSpringPlane = false;
	hasSpringTop   = false;
	CalculateBoneTransform(&currentAnimation->GetRootNode(), glm::mat4(1.0f));
}
	
void Animator::CalculateBoneTransform(const AssimpNodeData* node, glm::mat4 parentTransform, bool isInLayer, glm::mat4 layerParentTransform)
{
	std::string nodeName = node->name;
	glm::mat4   nodeTransform = node->transformation;
	
	Bone* bone = currentAnimation->FindBone(nodeName);
	if (bone)
	{
	    bone->Update(currentTime);
	    nodeTransform = bone->GetLocalTransform();
	}

	if (previousAnimation)
	{
		const bool isFrozen = isFadingFromFrozen && nodeWalkIndex < frozenLocals.size();
		const glm::mat4 from = isFrozen ? frozenLocals[nodeWalkIndex] : GetPreviousLocalTransform(node);
		nodeTransform = BlendTransforms(from, nodeTransform, GetBlendFactor());
	}
	if (blendedLocals.size() <= nodeWalkIndex)
		blendedLocals.resize(nodeWalkIndex + 1, glm::mat4(1.0f));
	blendedLocals[nodeWalkIndex] = nodeTransform;

	// The layer's root and everything below it in the tree (the bones it carries) follow the layer.
	// The root keeps the layer's turn relative to the whole character, not to its parent: a block whose hips stand turned
	// would otherwise twist the upper body sideways on top of walking hips that face forward
	const bool hasLayer = layerAnimation && layerWeight > 0.0f;
	const glm::mat4 layerLocal  = hasLayer ? GetLayerLocalTransform(node) : glm::mat4(1.0f);
	const glm::mat4 layerGlobal = layerParentTransform * layerLocal;

	const bool isLayerRoot = !isInLayer && hasLayer && nodeName == layerRootNode;
	isInLayer = isInLayer || isLayerRoot;
	if (isInLayer && hasLayer)
	{
		glm::mat4 target = layerLocal;
		if (isLayerRoot)
		{
			target = glm::inverse(parentTransform) * layerGlobal;
			target[3] = nodeTransform[3];
		}

		const float eased = layerWeight * layerWeight * (3.0f - 2.0f * layerWeight);
		nodeTransform = BlendTransforms(nodeTransform, target, eased);
	}

	glm::mat4 globalTransform = parentTransform * nodeTransform;

	if (!extraRotations.empty())
	{
		auto extra = extraRotations.find(nodeName);
		if (extra != extraRotations.end())
		{
			// The turn is given in the space of the model; the tree is in the space of the file's root (an FBX may be Z-up)
			const glm::mat4 toModel   = currentModel->GetGlobalInverseTransform();
			const glm::mat4 rotation  = glm::inverse(toModel) * glm::mat4_cast(extra->second) * toModel;
			const glm::vec3 pivot     = glm::vec3(globalTransform[3]);
			glm::mat4 turn = rotation;
			turn[3] = glm::vec4(pivot - glm::mat3(rotation) * pivot, 1.0f);
			globalTransform = turn * globalTransform;
		}
	}

	if (springStep > 0.0f && !springs.planeNode.empty() && nodeName == springs.planeNode)
	{
		const glm::mat4 planeWorld = worldTransform * (currentModel->GetGlobalInverseTransform() * globalTransform);
		springPlanePoint = glm::vec3(planeWorld[3]);
		springPlaneTurn  = glm::quat_cast(glm::mat3(glm::normalize(glm::vec3(planeWorld[0])), glm::normalize(glm::vec3(planeWorld[1])),
		                                            glm::normalize(glm::vec3(planeWorld[2]))));
		hasSpringPlane   = true;
	}
	if (springStep > 0.0f && !springs.planeNodeTop.empty() && nodeName == springs.planeNodeTop)
	{
		const glm::mat4 topWorld = worldTransform * (currentModel->GetGlobalInverseTransform() * globalTransform);
		springTopPoint = glm::vec3(topWorld[3]);
		springTopTurn  = glm::quat_cast(glm::mat3(glm::normalize(glm::vec3(topWorld[0])), glm::normalize(glm::vec3(topWorld[1])),
		                                          glm::normalize(glm::vec3(topWorld[2]))));
		hasSpringTop   = true;
	}
	if (springStep > 0.0f && IsSpringBone(nodeName))
		ApplySpring(node, globalTransform);

	if (nodeWalkIndex < nodeModelTransforms.size())
		nodeModelTransforms[nodeWalkIndex] = currentModel->GetGlobalInverseTransform() * globalTransform;
	nodeWalkIndex++;
	
	auto& boneInfoMap = currentModel->GetBoneNameToInfo();
	if (boneInfoMap.count(nodeName))
	{
		const auto& info = boneInfoMap.at(nodeName);
	    finalBoneMatrices[info.id] = currentModel->GetGlobalInverseTransform() * globalTransform * info.offset;
	}
	
	for (const auto& child : node->children)
	    CalculateBoneTransform(&child, globalTransform, isInLayer, layerGlobal);
}

bool Animator::IsSpringBone(const std::string& name) const
{
	for (const std::string& prefix : springPrefixes)
		if (name.compare(0, prefix.size(), prefix) == 0)
			return true;
	return false;
}

void Animator::SetSpringBones(const SpringBoneSettings& settings)
{
	springs = settings;
	springStates.clear();
	springCapsules.clear();
	springColliderNames.clear();

	// "Cape_,Loin_": every bone whose name starts with one of them
	springPrefixes.clear();
	size_t from = 0;
	while (from < settings.prefix.size())
	{
		size_t comma = settings.prefix.find(',', from);
		if (comma == std::string::npos)
			comma = settings.prefix.size();
		if (comma > from)
			springPrefixes.push_back(settings.prefix.substr(from, comma - from));
		from = comma + 1;
	}

	// "Thigh_L>Calf_L,Calf_L>Foot_L": capsules between two nodes
	std::string list = settings.colliders;
	size_t start = 0;
	while (start < list.size())
	{
		size_t end = list.find(',', start);
		if (end == std::string::npos)
			end = list.size();
		const std::string pair = list.substr(start, end - start);
		const size_t arrow = pair.find('>');
		if (arrow != std::string::npos)
			springColliderNames.push_back({ pair.substr(0, arrow), pair.substr(arrow + 1) });
		start = end + 1;
	}
}

void Animator::UpdateSpringColliders()
{
	springCapsules = ownerCapsules;
	if (!currentModel)
		return;
	for (const auto& [from, to] : springColliderNames)
	{
		unsigned int a = 0, b = 0;
		glm::mat4 first, second;
		if (currentModel->TryGetNodeIndex(from, a) && currentModel->TryGetNodeIndex(to, b)
			&& TryGetNodeModelTransform(a, first) && TryGetNodeModelTransform(b, second))
		{
			springCapsules.push_back({ glm::vec3(worldTransform * first[3]), glm::vec3(worldTransform * second[3]) });
		}
	}
}

// One spring bone: its end simulated in the world, the bone turned towards it (the bones below follow)
void Animator::ApplySpring(const AssimpNodeData* node, glm::mat4& globalTransform)
{
	const glm::mat4 toModel     = currentModel->GetGlobalInverseTransform();
	const glm::mat4 modelGlobal = toModel * globalTransform;

	SpringState& state = springStates[node->name];
	const glm::quat chainTurn = state.hasParent ? state.chainTurn : glm::quat(1.0f, 0.0f, 0.0f, 0.0f);
	const int       depth     = state.hasParent ? state.depth : 0;
	glm::quat       turnHere  = glm::quat(1.0f, 0.0f, 0.0f, 0.0f);
	// The spring bones below learn the turn given to this one (whatever happens to it here)
	auto tellChildren = [&]()
	{
		for (const AssimpNodeData& child : node->children)
		{
			if (!IsSpringBone(child.name))
				continue;
			SpringState& below = springStates[child.name];
			below.chainTurn = turnHere * chainTurn;
			below.depth     = depth + 1;
			below.hasParent = true;
		}
	};

	// Where the animation puts its end: its first child's resting place, or along the bone (its local Y)
	glm::vec3 localTail = glm::vec3(0.0f, 0.3f, 0.0f);
	if (!node->children.empty())
		localTail = glm::vec3(node->children.front().transformation[3]);
	const glm::vec3 head     = glm::vec3(worldTransform * modelGlobal[3]);
	const glm::vec3 animated = glm::vec3(worldTransform * modelGlobal * glm::vec4(localTail, 1.0f));
	const float     length   = glm::length(animated - head);
	if (length < 0.0001f)
	{
		tellChildren();
		return;
	}

	// (first seen, or the whole body put somewhere else in one frame - a teleport, a placing, a spawn: from the pose)
	if (!state.isSet || glm::length(head - state.head) > 1.0f)
	{
		state.tail = state.previous = animated;
		state.isSet = true;
		state.hasPlaneSide = false;
		state.hasTopSide   = false;
	}
	// The side of the plane node it belongs on: where the animation first has it, kept in the node's own turn
	auto sideOf = [&animated](bool hasNode, const glm::vec3& point, const glm::quat& turn, glm::vec3& kept, bool& isKept)
	{
		if (!hasNode)
			return glm::vec3(0.0f);
		if (!isKept)
		{
			glm::vec3 side = animated - point;
			side.y = 0.0f;
			if (glm::length(side) <= 1e-4f)
				return glm::vec3(0.0f);
			kept   = glm::inverse(turn) * glm::normalize(side);
			isKept = true;
		}
		glm::vec3 side = turn * kept;
		side.y = 0.0f;
		return glm::length(side) > 1e-4f ? glm::normalize(side) : glm::vec3(0.0f);
	};
	glm::vec3 planeSide   = sideOf(hasSpringPlane, springPlanePoint, springPlaneTurn, state.planeSide, state.hasPlaneSide);
	glm::vec3 planeOrigin = springPlanePoint;
	const glm::vec3 topSide = sideOf(hasSpringTop, springTopPoint, springTopTurn, state.topSide, state.hasTopSide);
	if (glm::length(topSide) > 0.5f)
	{
		// (a chest spun more than 90 degrees from the hips: the whole cape keeps behind the chest it hangs from)
		const float toHips = glm::length(planeSide) > 0.5f && glm::dot(topSide, planeSide) > 0.0f
			? glm::clamp(float(depth) / glm::max(springs.planeBlendBones, 1e-3f), 0.0f, 1.0f) : 0.0f;
		const glm::vec3 blended = glm::mix(topSide, planeSide, toHips);
		planeSide   = glm::length(blended) > 1e-4f ? glm::normalize(blended) : topSide;
		planeOrigin = glm::mix(springTopPoint, springPlanePoint, toHips);
	}
	state.head = head;

	// Verlet: it keeps its speed (less some), falls, and is pulled back towards the animation
	const float step      = springStep;
	const float frames    = step * 60.0f;
	const float stiffness = glm::clamp(springs.stiffness * glm::pow(glm::max(springs.stiffnessFalloff, 0.0f), float(depth)), 0.0f, 1.0f);
	const float keep      = glm::pow(1.0f - glm::clamp(springs.damping, 0.0f, 1.0f), frames);
	const float pullBack  = 1.0f - glm::pow(1.0f - stiffness, frames);
	const glm::vec3 down = glm::vec3(0.0f, -1.0f, 0.0f);
	auto hanging = [&](const glm::vec3& direction)
	{
		if (springs.hang <= 0.0f || glm::dot(direction, down) > 0.99999f)
			return direction;
		return glm::normalize(glm::slerp(glm::quat(1.0f, 0.0f, 0.0f, 0.0f), glm::rotation(direction, down),
		                                 glm::clamp(springs.hang, 0.0f, 1.0f)) * direction);
	};
	const glm::vec3 target = head + hanging((animated - head) / length) * length;
	// (the wind flutters each bone a little at its own beat: cloth, not a board)
	const float flutter = 0.75f + 0.25f * std::sin(windClock * 9.0f + float(depth) * 1.3f);
	const glm::vec3 pushed = springWind * springs.windResponse * flutter;
	glm::vec3 tail = state.tail + (state.tail - state.previous) * keep + (glm::vec3(0.0f, -springs.gravity, 0.0f) + pushed) * step * step;
	tail += (target - tail) * pullBack;
	if (springs.maxSpeed > 0.0f)
	{
		const glm::vec3 moved = tail - state.tail;
		const float     most  = springs.maxSpeed * step;
		if (glm::length(moved) > most)
			tail = state.tail + glm::normalize(moved) * most;
	}

	// Out of the colliders' capsules (the legs walk inside the cape, the cape stays outside them)
	if (springs.colliderWidth <= 0.0f)
	{
		for (const auto& [from, to] : springCapsules)
		{
			const glm::vec3 axis  = to - from;
			const float     along = glm::clamp(glm::dot(tail - from, axis) / glm::max(glm::dot(axis, axis), 1e-6f), 0.0f, 1.0f);
			const glm::vec3 closest = from + axis * along;
			const glm::vec3 away  = tail - closest;
			const float     gap   = glm::length(away);
			if (gap < springs.colliderRadius)
				tail = closest + (gap > 1e-5f ? away / gap : glm::normalize(animated - closest + glm::vec3(0.0f, 0.0f, 1e-3f))) * springs.colliderRadius;
		}
	}
	else
	{
		// The bone and a strip to each side of it (across the plane node's side, or the model's X): every point of
		// it out of every capsule, the end moved so the point deepest in goes out (pushed towards its own side of the
		// plane node, straight to its own side of it: a leg come through the cape stays in front of it)
		glm::vec3 across = glm::length(planeSide) > 0.5f ? glm::vec3(planeSide.z, 0.0f, -planeSide.x)
		                                                 : glm::normalize(glm::vec3(worldTransform[0]));
		for (int pass = 0; pass < 2; pass++)
		{
			glm::vec3 push = glm::vec3(0.0f);
			for (const float along : { 0.25f, 0.5f, 0.75f, 1.0f })
			{
				for (const float aside : { -1.0f, -0.5f, 0.0f, 0.5f, 1.0f })
				{
					const glm::vec3 point = head + (tail - head) * along + across * (aside * springs.colliderWidth);
					for (const auto& [from, to] : springCapsules)
					{
						const glm::vec3 axis    = to - from;
						const float     t       = glm::clamp(glm::dot(point - from, axis) / glm::max(glm::dot(axis, axis), 1e-6f), 0.0f, 1.0f);
						const glm::vec3 closest = from + axis * t;
						const glm::vec3 away    = point - closest;
						const float     gap     = glm::length(away);
						if (gap >= springs.colliderRadius)
							continue;
						glm::vec3 needed;
						if (glm::length(planeSide) > 0.5f)
						{
							// straight out to its own side of the plane node (pushed aside, the cape flapped sideways)
							const float ahead = glm::dot(away, planeSide);
							const float aside2 = glm::max(gap * gap - ahead * ahead, 0.0f);
							if (aside2 >= springs.colliderRadius * springs.colliderRadius)
								continue;
							needed = planeSide * ((glm::sqrt(springs.colliderRadius * springs.colliderRadius - aside2) - ahead) / along);
						}
						else
							needed = (gap > 1e-5f ? away / gap : glm::vec3(0.0f, 0.0f, 1.0f)) * ((springs.colliderRadius - gap) / along);
						if (glm::length(needed) > glm::length(push))
							push = needed;
					}
				}
			}
			if (glm::length(push) < 1e-5f)
				break;
			tail += push;
		}
	}

	// On the side of the plane node where it belongs (seen from above): never past it
	if (glm::length(planeSide) > 0.5f)
	{
		glm::vec3 side = animated - planeOrigin;
		side.y = 0.0f;
		const float least = glm::clamp(glm::dot(side, planeSide), 0.0f, 0.05f);
		const float gap   = glm::dot(tail - planeOrigin, planeSide);
		if (gap < least)
			tail += planeSide * (least - gap);
	}

	// The bone keeps its length, and never turns further than mostTurn from where the animation has it
	glm::vec3 wanted = glm::normalize(tail - head);
	const glm::vec3 rest = (animated - head) / length;
	auto limitTurn = [&wanted](const glm::vec3& from, float degrees)
	{
		const float angle = glm::acos(glm::clamp(glm::dot(from, wanted), -1.0f, 1.0f));
		const float most  = glm::radians(degrees);
		if (angle > most)
		{
			const glm::vec3 side = glm::cross(from, wanted);
			if (glm::length(side) > 1e-5f)
				wanted = glm::angleAxis(most, glm::normalize(side)) * from;
			else
				wanted = from;
		}
	};
	limitTurn(rest, springs.mostTurn);
	// ... nor further than its swing from where the animation alone (without the turns of the bones above) has it
	if (springs.swing > 0.0f)
	{
		const glm::vec3 alone = hanging(glm::normalize(glm::inverse(chainTurn) * rest));
		limitTurn(alone, springs.swing + springs.swingStep * float(depth));
	}
	tail = head + wanted * length;
	state.previous = state.tail;
	state.tail     = tail;

	if (glm::dot(rest, wanted) > 0.99999f)
	{
		tellChildren();
		return;
	}
	// The turn from the animated direction to the simulated one, in the world, said in the model's space
	const glm::quat worldTurn = glm::rotation(rest, wanted);
	turnHere = worldTurn;
	tellChildren();
	const glm::quat modelRotation = glm::quat_cast(glm::mat3(glm::normalize(glm::vec3(worldTransform[0])),
	                                                         glm::normalize(glm::vec3(worldTransform[1])),
	                                                         glm::normalize(glm::vec3(worldTransform[2]))));
	const glm::quat modelTurn = glm::inverse(modelRotation) * worldTurn * modelRotation;

	// (the tree is in the space of the file's root: as SetExtraRotation)
	const glm::mat4 rotation = glm::inverse(toModel) * glm::mat4_cast(modelTurn) * toModel;
	const glm::vec3 pivot    = glm::vec3(globalTransform[3]);
	glm::mat4 turn = rotation;
	turn[3] = glm::vec4(pivot - glm::mat3(rotation) * pivot, 1.0f);
	globalTransform = turn * globalTransform;
}

void Animator::SetExtraRotation(const std::string& nodeName, const glm::quat& modelSpaceRotation)
{
	extraRotations[nodeName] = modelSpaceRotation;
}

void Animator::SampleAtTime(float time)
{
	if (!currentAnimation)
		return;

	currentTime = time;
	CalculatePose();
}

}