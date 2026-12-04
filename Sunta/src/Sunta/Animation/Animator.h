#pragma once
#include <unordered_map>
#include <glm/gtc/quaternion.hpp>
#include <assimp/anim.h>
#include "Renderer/Model.h"
#include "Bone.h"
#include "Animation.h"

namespace Sunta
{
	// Bones that hang and swing on their own (a cape, a loincloth, a tail, hair): every bone whose name starts with
	// one of the 'prefix' list ("Cape_,Loin_") follows the animation only loosely. Its end is a point of its own in the world that keeps its speed
	// ('damping' 0..1 slows it), falls with 'gravity' (m/s^2) and is pulled back towards where the animation puts it
	// ('stiffness' 0..1 a frame at 60 fps); it never goes into the capsules from one node to another ('colliders':
	// pairs "Thigh_L>Calf_L") of 'colliderRadius' meters. The bone then turns towards that point (at most 'mostTurn'
	// degrees) and the bones below it follow
	struct SpringBoneSettings
	{
		std::string prefix;
		float       stiffness      = 0.12f;
		float       damping        = 0.12f;
		float       gravity        = 6.0f;
		std::string colliders;
		float       colliderRadius = 0.13f;
		float       mostTurn       = 75.0f;
	};

	class Animator 
	{
	private:
	    float                  currentTime = 0.0f;
	    float                  deltaTime   = 0.0f;
	
	    Animation*             currentAnimation = nullptr;
	    Model*                 currentModel     = nullptr;

	    // A looping animation starts over at the end, one played once stops on its last frame
	    bool                   isLooping        = true;

	    // How fast the main animation plays (1 = as made). Walking slower than the clip plays it slower, so feet don't slide
	    float                  playbackSpeed    = 1.0f;

	    // While one animation changes into another, the old one is still played and fades out (see CrossFadeTo)
	    Animation*             previousAnimation = nullptr;
	    float                  previousTime      = 0.0f;
	    float                  blendTime         = 0.0f;
	    float                  blendDuration     = 0.0f;
	    bool                   isPreviousLooping = true;

	    // A layer over the main animation: from 'layerRootNode' up (e.g. the spine, the arms and what they hold) the bones
	    // follow 'layerAnimation' instead, faded in and out with 'layerWeight' (the legs keep walking while the arms block)
	    Animation*             layerAnimation   = nullptr;
	    std::string            layerRootNode;
	    float                  layerTime        = 0.0f;
	    bool                   isLayerLooping   = true;
	    float                  layerWeight      = 0.0f;
	    float                  layerTarget      = 0.0f;
	    float                  layerFadeSeconds = 0.0f;

	    // Every node of the model (bones and sockets) in the space of the model, in the order of Model::GetNodeNames
	    std::vector<glm::mat4> nodeModelTransforms;
	    unsigned int           nodeWalkIndex = 0;
	
		std::vector<glm::mat4> finalBoneMatrices = std::vector<glm::mat4>(200, glm::mat4(1.0f));

	    // Extra turns of bones on top of the animation (aiming the spine at an enemy), in the space of the model,
	    // around the bone's own position; the bones below follow
	    std::unordered_map<std::string, glm::quat> extraRotations;

	    // Spring bones (see SpringBoneSettings): their simulated ends in the world, the capsules of the colliders from
	    // the last pose, where the model stands in the world, and the step of time being simulated (0: no simulation)
	    struct SpringState
	    {
	        glm::vec3 tail     = glm::vec3(0.0f);
	        glm::vec3 previous = glm::vec3(0.0f);
	        bool      isSet    = false;
	    };
	    SpringBoneSettings                          springs;
	    std::unordered_map<std::string, SpringState> springStates;
	    std::vector<std::string>                    springPrefixes;
	    std::vector<std::pair<std::string, std::string>> springColliderNames;
	    std::vector<std::pair<glm::vec3, glm::vec3>> springCapsules;
	    glm::mat4                                   worldTransform = glm::mat4(1.0f);
	    float                                       springStep     = 0.0f;
	
	public:
	    Animator() = default;
	    Animator(Model* model);
	
	    void UpdateAnimation       (float deltaTime);
	    void PlayAnimation         (Animation* animation, bool shouldLoop = true);

	    // Only the main animation (not the fading old one, not the layer). Kept until changed
	    void  SetPlaybackSpeed(float speed) { playbackSpeed = speed; }
	    float GetPlaybackSpeed() const      { return playbackSpeed; }

	    // Changes to another animation smoothly: the old one fades out while the new one fades in
	    // Without a current animation (or with a zero duration) it is the same as PlayAnimation
	    // The same animation played once can be started again (two rolls in a row), a looping one just keeps playing
	    void CrossFadeTo           (Animation* animation, float durationSeconds, bool shouldLoop = true);
	    // 'layerParentTransform': where the parent is in the pose of the layer's animation (the layer's root keeps that turn)
	    void CalculateBoneTransform(const AssimpNodeData* node, glm::mat4 parentTransform, bool isInLayer = false,
	                                glm::mat4 layerParentTransform = glm::mat4(1.0f));

	    // Plays 'animation' over the main one on the bones from 'rootNodeName' up (the upper body), fading in for 'fadeSeconds'
	    // Playing the same layer again keeps it going. ClearLayer fades it out, then the main animation has every bone again
	    void SetLayer  (Animation* animation, const std::string& rootNodeName, float fadeSeconds, bool shouldLoop = true);
	    void ClearLayer(float fadeSeconds);
	    inline const Animation* GetLayerAnimation() const { return layerTarget > 0.0f ? layerAnimation : nullptr; }

	    // How far the layer's animation is (0..1), and whether one played once reached its last frame
	    float GetLayerProgress() const;
	    bool  IsLayerFinished () const;

		// For Raycasting Boundding Box fixes
		void SampleAtTime(float time);

	    const std::vector<glm::mat4>& GetFinalBoneMatrices() const { return finalBoneMatrices; }
	    inline const Animation*       GetCurrentAnimation () const { return currentAnimation;  }

	    // A turn of one bone in the space of the model added after the animation (identity removes it)
	    void SetExtraRotation(const std::string& nodeName, const glm::quat& modelSpaceRotation);
	    void ClearExtraRotations() { extraRotations.clear(); }

	    // Bones that swing on their own (an empty prefix: none). The model's place in the world is given every frame
	    // before UpdateAnimation (the ends of the bones swing when the character moves or turns)
	    void SetSpringBones(const SpringBoneSettings& settings);
	    void SetWorldTransform(const glm::mat4& transform) { worldTransform = transform; }

	    // How far the current animation is: 0 at the start, 1 at the end
	    float GetProgress() const;

	    // True when an animation played once reached its last frame (never for a looping one)
	    bool  IsFinished () const;

	    // Where a node of the model is right now, in the space of the model (index from Model::TryGetNodeIndex)
	    bool  TryGetNodeModelTransform(unsigned int nodeIndex, glm::mat4& outTransform) const;

	    // While CrossFadeTo fades the old animation out: true, and how far the fade is (0 = only the old one, 1 = only
	    // the new one, eased). Without a fade GetCrossFade is 1 (tests write it to tell a blend from a cut)
	    bool  IsCrossFading() const { return previousAnimation != nullptr; }
	    float GetCrossFade () const { return previousAnimation ? GetBlendFactor() : 1.0f; }

	    // Where the current animation is, in seconds from its start (a clip without its ticks per second plays 25 of them)
	    float GetClipSeconds() const
	    {
	        if (!currentAnimation)
	            return 0.0f;
	        const float ticksPerSecond = currentAnimation->GetTicksPerSecond() != 0.0f ? currentAnimation->GetTicksPerSecond() : 25.0f;
	        return currentTime / ticksPerSecond;
	    }

	private:
	    void      CalculatePose            ();
	    void      AdvanceBlend             (float deltaTime);
	    void      AdvanceLayer             (float deltaTime);
	    glm::mat4 GetLayerLocalTransform   (const AssimpNodeData* node);
	    float     GetBlendFactor           () const;
	    void      ApplySpring              (const AssimpNodeData* node, glm::mat4& globalTransform);
	    void      UpdateSpringColliders    ();
	    bool      IsSpringBone             (const std::string& name) const;
	    glm::mat4 GetPreviousLocalTransform(const AssimpNodeData* node);
	};
}