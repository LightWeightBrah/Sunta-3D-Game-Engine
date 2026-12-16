#pragma once

#include <string>
#include <glm/glm.hpp>

namespace Sunta
{

// A text read aloud while the game goes on (as the lore books of Diablo III): picking up a book starts its voice, a
// small sign in the lower right corner tells what is being read and that X stops it. The words themselves are read
// in the inventory (InventoryScreen), where the voice can also be started again
class Narration
{
public:
	// Starts reading 'voiceSound' (the music quiets under it); a reading already going is stopped first.
	// 'seconds': how long the reading lasts when no voice can be heard (the game muted, no voice file)
	static void Start(const std::string& title, const std::string& voiceSound, float seconds);

	static void Stop();

	// True while 'title' is being read
	static bool IsReading(const std::string& title);

	// Call once per frame while the game plays: X stops the reading, a voice that ended clears the sign
	static void Update(float deltaTime);

	// The small sign in the corner of the game's area (after the HUD)
	static void Draw(const glm::vec2& areaTopLeft, const glm::vec2& areaSize);

	// When the game starts or stops: nothing is read
	static void Reset();

private:
	static inline std::string  title;
	static inline unsigned int voice     = 0;
	static inline bool         isReading = false;
	static inline float        secondsLeft = 0.0f;   // (only when no voice is heard)
	static inline float        shownSeconds = 0.0f;  // (the sign fades in)
};

}
