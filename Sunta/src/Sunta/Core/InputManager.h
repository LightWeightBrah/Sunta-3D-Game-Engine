#pragma once
#include <GLFW/glfw3.h>
#include <glm/glm.hpp>

#include "Events/EventTypes.h"

namespace Sunta
{
	class InputManager
	{
	private:
		static bool			keysPressed[1024];
		static bool			keysChanged[1024];
		static bool			newPress[1024];

		static constexpr int MouseButtonCount = 8;
		static bool			mouseButtonsPressed[MouseButtonCount];
		static bool			mouseButtonsChanged[MouseButtonCount];
	
		static glm::vec2	mousePosition;
		static glm::vec2	lastMousePosition;
		static glm::vec2	mouseDelta;
		static bool			firstMouse;
	
		static float		scrollOffset;
	
	public:
		static void Init();

		static void OnKeyPressed (const KeyPressedEvent&  event);
		static void OnKeyReleased(const KeyReleasedEvent& event);
		static void OnMouseMoved (const MouseMovedEvent&  event);
		static void OnMouseScroll(const MouseScrollEvent& event);
		static void OnMouseButtonPressed (const MouseButtonPressedEvent&  event);
		static void OnMouseButtonReleased(const MouseButtonReleasedEvent& event);
	
		// First press only, excluding OS repeats while capturing a binding.
		static bool IsNewPress(int key) { return key >= 0 && key < 1024 && newPress[key]; }
		static bool IsKeyPressed (int keyCode);
		static bool IsKeyDown	 (int keyCode);

		// Held now / pressed this frame (button = SUNTA_MOUSE_BUTTON_LEFT etc.)
		static bool IsMouseButtonPressed(int button);
		static bool IsMouseButtonDown   (int button);
	
		static void Clear();
	
		static glm::vec2 GetMousePosition(); // Absolute position in framebuffer pixels
		static glm::vec2 GetMouseDelta()		{ return mouseDelta;	}
		static float	 GetScrollOffset()		{ return scrollOffset;	}
		
		static void ResetScroll()				{ scrollOffset = 0.0f;	}
	
		static void SetFirstMouse(bool value)	{ firstMouse = value;   }

		// Mouse movement that didn't come from the mouse (input playback in tests)
		static void AddMouseDelta(const glm::vec2& delta) { mouseDelta += delta; }
	};
}