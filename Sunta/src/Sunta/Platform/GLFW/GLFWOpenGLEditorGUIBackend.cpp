#include "Core/SuntaPreCompiled.h"
#include "GLFWOpenGLEditorGUIBackend.h"

#include "imgui/imgui.h"
#include "imgui/backends/imgui_impl_glfw.h"
#include "imgui/backends/imgui_impl_opengl3.h"
#include "Renderer/RendererAPI.h"
#include "Core/InputPlayback.h"
#include "Core/KeyCodes.h"
#include <GLFW/glfw3.h>

namespace Sunta
{

namespace
{

// The keys a test script may press for the GUI (its codes are GLFW's): editing a field, moving in it, closing it
ImGuiKey ToGuiKey(int code)
{
	if (code >= SUNTA_KEY_A && code <= SUNTA_KEY_A + 25)
		return static_cast<ImGuiKey>(ImGuiKey_A + (code - SUNTA_KEY_A));
	switch (code)
	{
	case SUNTA_KEY_ENTER:		  return ImGuiKey_Enter;
	case SUNTA_KEY_TAB:			  return ImGuiKey_Tab;
	case SUNTA_KEY_ESCAPE:		  return ImGuiKey_Escape;
	case SUNTA_KEY_BACKSPACE:	  return ImGuiKey_Backspace;
	case SUNTA_KEY_DELETE:		  return ImGuiKey_Delete;
	case SUNTA_KEY_LEFT:		  return ImGuiKey_LeftArrow;
	case SUNTA_KEY_RIGHT:		  return ImGuiKey_RightArrow;
	case SUNTA_KEY_UP:			  return ImGuiKey_UpArrow;
	case SUNTA_KEY_DOWN:		  return ImGuiKey_DownArrow;
	case SUNTA_KEY_LEFT_CONTROL:  return ImGuiKey_LeftCtrl;
	case SUNTA_KEY_LEFT_SHIFT:	  return ImGuiKey_LeftShift;
	default:					  return ImGuiKey_None;
	}
}

// The script's pointer drawn over everything (a hidden window has no system pointer): an arrow, and a ring while
// the left button is held, so a recording of the editor shows where each click lands
void DrawScriptPointer(const glm::vec2& at)
{
	ImDrawList* draw = ImGui::GetForegroundDrawList(ImGui::GetMainViewport());
	const ImVec2 tip(ImGui::GetMainViewport()->Pos.x + at.x, ImGui::GetMainViewport()->Pos.y + at.y);
	if (InputPlayback::IsMouseButtonHeldByScript(0))
	{
		draw->AddCircleFilled(tip, 16.0f, IM_COL32(255, 200, 80, 90), 24);
		draw->AddCircle(tip, 16.0f, IM_COL32(255, 200, 80, 230), 24, 2.5f);
	}
	const float s = 1.4f;
	const ImVec2 points[] = {
		tip,
		ImVec2(tip.x,			   tip.y + 17.0f * s),
		ImVec2(tip.x + 4.5f * s,  tip.y + 13.0f * s),
		ImVec2(tip.x + 7.5f * s,  tip.y + 19.5f * s),
		ImVec2(tip.x + 10.0f * s, tip.y + 18.5f * s),
		ImVec2(tip.x + 7.0f * s,  tip.y + 12.0f * s),
		ImVec2(tip.x + 12.0f * s, tip.y + 12.0f * s),
	};
	draw->AddConcavePolyFilled(points, 7, IM_COL32(255, 255, 255, 255));
	draw->AddPolyline(points, 7, IM_COL32(0, 0, 0, 255), ImDrawFlags_Closed, 1.5f);
}

}

GLFWOpenGLEditorGUIBackend::~GLFWOpenGLEditorGUIBackend()
{

}

void GLFWOpenGLEditorGUIBackend::Init(void* window)
{
	IMGUI_CHECKVERSION();
	ImGui::CreateContext();
	ImGuiIO& io = ImGui::GetIO(); (void)io;

	io.ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard;   // Enable Keyboard Controls
	io.ConfigFlags |= ImGuiConfigFlags_NavEnableGamepad;    // Enable Gamepad Controls
	io.ConfigFlags |= ImGuiConfigFlags_DockingEnable;		// Enable Docking
	// Panels pulled out of the application become windows of their own - not in a scripted run (SUNTA_INPUT_SCRIPT):
	// its pictures and recordings are of the main window only, a popup in a window of its own would be missing
	const char* inputScript = std::getenv("SUNTA_INPUT_SCRIPT");
	if (!inputScript || !*inputScript)
		io.ConfigFlags |= ImGuiConfigFlags_ViewportsEnable; // Enable Pulling Window Out Of Application

	//ImGuiStyle& style = ImGui::GetStyle();
	//style.ScaleAllSizes(main_scale);
	//style.FontScaleDpi = main_scale;

	ImGui_ImplGlfw_InitForOpenGL((GLFWwindow*)window, true);

	// ImplOpenGL3 is OpenGL beggining from version 3.0 (first MODERN OpenGL),
	// so it'll be the same even for (OpenGL version 4.6.0), it just means MODERN OpenGL
	// 
	//					     e.g #version 330
	const char* GLSLVersion = RendererAPI::GetConfig().ImGuiGLSLVersion.c_str();
	ImGui_ImplOpenGL3_Init(GLSLVersion);
}

void GLFWOpenGLEditorGUIBackend::Shutdown(void* window)
{
	ImGui_ImplOpenGL3_Shutdown();
	ImGui_ImplGlfw_Shutdown();
	ImGui::DestroyContext();
}

void GLFWOpenGLEditorGUIBackend::NewFrame(void* window)
{
	ImGui_ImplOpenGL3_NewFrame();
	ImGui_ImplGlfw_NewFrame();

	// A test script drives the pointer: its position and its buttons, as if the mouse did it (with viewports the
	// GUI works in the coordinates of the desktop)
	glm::vec2 cursor;
	if (InputPlayback::TryGetCursor(cursor))
	{
		ImGuiIO& io = ImGui::GetIO();
		int windowX = 0, windowY = 0;
		if (io.ConfigFlags & ImGuiConfigFlags_ViewportsEnable)
			glfwGetWindowPos((GLFWwindow*)window, &windowX, &windowY);
		// (a hidden window of a background test run never gets the system's focus: the script's clicks count anyway)
		io.AddFocusEvent(true);
		io.AddMousePosEvent(windowX + cursor.x, windowY + cursor.y);
		// (each press and release on its own: ImGui trickles them over the next frames, so a double click is seen)
		for (const auto& [button, isDown] : InputPlayback::TakeMouseButtonChanges())
		{
			if (button >= 0 && button < 3)
				io.AddMouseButtonEvent(button, isDown);
		}
		for (const auto& [code, isDown] : InputPlayback::TakeKeyChanges())
		{
			const ImGuiKey key = ToGuiKey(code);
			if (key == ImGuiKey_None)
				continue;
			io.AddKeyEvent(key, isDown);
			if (key == ImGuiKey_LeftCtrl)
				io.AddKeyEvent(ImGuiMod_Ctrl, isDown);
			else if (key == ImGuiKey_LeftShift)
				io.AddKeyEvent(ImGuiMod_Shift, isDown);
		}
		if (const float wheel = InputPlayback::TakeWheelSteps(); wheel != 0.0f)
			io.AddMouseWheelEvent(0.0f, wheel);
		for (const char letter : InputPlayback::TakeTypedText())
			io.AddInputCharacter(static_cast<unsigned char>(letter));
	}
	ImGui::NewFrame();
}

void GLFWOpenGLEditorGUIBackend::EndFrame(void* window)
{
	glm::vec2 cursor;
	if (InputPlayback::TryGetCursor(cursor))
		DrawScriptPointer(cursor);

	ImGui::Render();
	ImGui_ImplOpenGL3_RenderDrawData(ImGui::GetDrawData());

	if (ImGui::GetIO().ConfigFlags & ImGuiConfigFlags_ViewportsEnable)
	{
		ImGui::UpdatePlatformWindows();
		ImGui::RenderPlatformWindowsDefault();
	}
}

void GLFWOpenGLEditorGUIBackend::Render(void* window)
{

}

}