#include "Core/SuntaPreCompiled.h"

#include "GLFWWindowImplementation.h"
#include "Core/FatalError.h"
#include "Core/BackgroundRun.h"
#include "Core/Log.h"
#include "Renderer/Renderer.h"
#include "Events/EventBus.h"
#include "Events/EventTypes.h"
#include "GLFWOpenGLEditorGUIBackend.h"
#include "Platform/OpenGL/OpenGLGraphicsContext.h"
#include "Renderer/RendererAPI.h"
#include "Core/Assert.h"
#include "Core/EngineAssets.h"
#include "Core/VirtualFileSystem.h"

#include <algorithm>
#include <stb/stb_image.h>

#include <GLFW/glfw3.h>

namespace Sunta
{

GLFWWindowImplementation::GLFWWindowImplementation(const std::string& title, int width, int height, bool fullscreen)
	: title(title)
	, width(width)
	, height(height)
{
	isFullscreen = fullscreen;
	engineModeChangedID = EventBus::Subscribe<EngineModeChangedEvent>([this](const auto& event) { OnEngineModeChanged(event); });
	Init();
}

GLFWWindowImplementation::~GLFWWindowImplementation()
{
	Shutdown();
}

void GLFWWindowImplementation::Init()
{
	if (!glfwInit())
		FatalError::Report("Couldn't start the window system (GLFW).");

#if defined(SUNTA_PLATFORM_LINUX)
	SUNTA_ENGINE_LOG_INFO("GLFW display backend: {0}", glfwGetPlatform() == GLFW_PLATFORM_WAYLAND ? "Wayland" : "X11");
#endif

	GraphicsContext::Configure();

	glfwWindowHint(GLFW_VISIBLE, GLFW_FALSE);

	float xScale = 1.0f, yScale = 1.0f;
	GLFWmonitor* primaryMonitor = glfwGetPrimaryMonitor();

	if (primaryMonitor)
		glfwGetMonitorContentScale(primaryMonitor, &xScale, &yScale);
	else
		SUNTA_ENGINE_LOG_WARNING("Primary monitor not found, using default scale 1.0f");

	// A hidden window cannot be shown with glfwShowWindow after attaching a monitor.
	// Create fullscreen directly so Wayland negotiates its size before the first buffer
	// and Cocoa orders the window to the front. Background runs always pass false.
	const GLFWvidmode* mode = isFullscreen && primaryMonitor ? glfwGetVideoMode(primaryMonitor) : nullptr;
	isFullscreen = mode != nullptr;
	if (mode)
	{
		windowedWidth = width;
		windowedHeight = height;
		window = glfwCreateWindow(mode->width, mode->height, title.c_str(), primaryMonitor, nullptr);
	}
	else
	{
		// Cocoa and Wayland scale logical window coordinates to framebuffer pixels.
		const bool wayland = glfwGetPlatform() == GLFW_PLATFORM_WAYLAND;
		if (!wayland && glfwGetPlatform() != GLFW_PLATFORM_COCOA)
		{
			width = static_cast<int>(width * xScale);
			height = static_cast<int>(height * yScale);
		}
		// Leave room for decorations on a small desktop, preserving the game's aspect ratio.
		if (primaryMonitor && !IsBackgroundRun() && width > 0 && height > 0)
		{
			int availableWidth = 0, availableHeight = 0;
			glfwGetMonitorWorkarea(primaryMonitor, nullptr, nullptr, &availableWidth, &availableHeight);
			// GLFW reports the Wayland output mode in physical pixels.
			if (wayland && xScale > 0 && yScale > 0)
			{
				availableWidth = static_cast<int>(availableWidth / xScale);
				availableHeight = static_cast<int>(availableHeight / yScale);
			}
			// Wayland reports the whole output, including the desktop panel.
			// GLFW clears a buffer before mapping the surface. Keep that buffer
			// inside the decorated work area even on short displays.
			const int heightLimit = std::max(1, availableHeight - (wayland ? 80 : 40));
			if (availableWidth > 0 && availableHeight > 0 &&
				(width > availableWidth || height > heightLimit))
			{
				float scale = std::min(0.95f * availableWidth / width, 0.9f * availableHeight / height);
				if (wayland)
					scale = std::min(scale, static_cast<float>(heightLimit) / height);
				width = std::max(1, static_cast<int>(width * scale));
				height = std::max(1, static_cast<int>(height * scale));
			}
		}
		window = glfwCreateWindow(width, height, title.c_str(), nullptr, nullptr);
	}

	if (!window)
	{
		const char* glfwErrorDescription = nullptr;
		glfwGetError(&glfwErrorDescription);

		const std::string details = glfwErrorDescription ? glfwErrorDescription : "unknown error";

		glfwTerminate();
		const auto& config = RendererAPI::GetConfig();
		FatalError::Report("Couldn't create the window. The game requires OpenGL " +
			std::to_string(config.OpenGLMajor) + "." + std::to_string(config.OpenGLMinor) + ".\n\nDetails: " + details);
	}

	isShown = isFullscreen;
	glfwGetFramebufferSize(window, &width, &height);

	SetDefaultIcon();

	graphicsContext = GraphicsContext::Create(window);
	graphicsContext->Init();

	glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);
	glfwSetWindowUserPointer(window, this);

	SetCallbacks();
}

void GLFWWindowImplementation::SetCallbacks()
{
	glfwSetFramebufferSizeCallback(window, [](GLFWwindow* window, int width, int height)
		{
			// If we are closing the window don't publish resize events
			if (glfwWindowShouldClose(window))
				return;

			// only publish resize event if window isn't minimized
			if (width <= 0 || height <= 0)
				return;

			// we must do this to set new width, height, cause of lambda
			// we cant do here this->width = width
			auto& data = *(GLFWWindowImplementation*)glfwGetWindowUserPointer(window);
			data.width = width;
			data.height = height;

			EventBus::Publish(WindowResizeEvent{ width, height });
		});

	glfwSetDropCallback(window, [](GLFWwindow*, int count, const char** paths)
		{
			std::vector<std::string> droppedPaths;
			droppedPaths.reserve(count);

			for (unsigned int i = 0; i < count; i++)
			{
				droppedPaths.push_back(paths[i]);
			}

			EventBus::Publish(FileDroppedEvent{ droppedPaths });
		});

	glfwSetCursorPosCallback(window, [](GLFWwindow* window, double xPosition, double yPosition)
		{
			EventBus::Publish(MouseMovedEvent{ static_cast<float>(xPosition), static_cast<float>(yPosition) });
		});

	glfwSetKeyCallback(window, [](GLFWwindow* window, int key, int scancode, int action, int mods)
		{
			switch (action)
			{
			case GLFW_PRESS:   EventBus::Publish(KeyPressedEvent{ key }); break;
			case GLFW_REPEAT:  EventBus::Publish(KeyPressedEvent{ key }); break;
			case GLFW_RELEASE: EventBus::Publish(KeyReleasedEvent{ key }); break;

			}
		});

	glfwSetScrollCallback(window, [](GLFWwindow* window, double xOffset, double yOffset)
		{
			EventBus::Publish(MouseScrollEvent{ static_cast<float>(xOffset), static_cast<float>(yOffset) });
		});

	glfwSetMouseButtonCallback(window, [](GLFWwindow* window, int button, int action, int mods)
		{
			if (action == GLFW_PRESS)
				EventBus::Publish(MouseButtonPressedEvent{ button });
			else if (action == GLFW_RELEASE)
				EventBus::Publish(MouseButtonReleasedEvent{ button });
		});

	glfwSetWindowCloseCallback(window, [](GLFWwindow* window)
		{
			// GLFW already marked the window as closing. It stays open until the application agrees to close,
			// because the editor may ask about unsaved changes first (Application hides the window when it closes)
			glfwSetWindowShouldClose(window, GLFW_FALSE);
			EventBus::Publish(WindowCloseEvent{});

		});
}

void GLFWWindowImplementation::Shutdown()
{
	if (!window)
		return;

	EventBus::Unsubscribe(engineModeChangedID);

	glfwDestroyWindow(window);
	window = nullptr;
	SUNTA_ENGINE_LOG_INFO("GLFW Window destroyed on destructor");
}

void GLFWWindowImplementation::Update()
{
	glfwPollEvents();

	if (glfwWindowShouldClose(window))
		return;

	graphicsContext->SwapBuffers();
}

void GLFWWindowImplementation::EnableMouseCursor(bool enabled)
{
	glfwSetInputMode(window, GLFW_CURSOR, enabled ? GLFW_CURSOR_NORMAL : GLFW_CURSOR_DISABLED);
}

void GLFWWindowImplementation::SetAsGraphicsTarget()
{
	graphicsContext->MakeContextCurrent();
}


void GLFWWindowImplementation::Show()
{
	glfwShowWindow(window);
	isShown = true;

	if (isMaximizedWhenShown)
		glfwMaximizeWindow(window);
	isMaximizedWhenShown = false;
}

void GLFWWindowImplementation::CenterOnScreen()
{
	GLFWmonitor* monitor = glfwGetPrimaryMonitor();
	if (!monitor || isFullscreen)
		return;

	int areaX = 0, areaY = 0, areaWidth = 0, areaHeight = 0;
	glfwGetMonitorWorkarea(monitor, &areaX, &areaY, &areaWidth, &areaHeight);

	int windowWidth = 0, windowHeight = 0;
	glfwGetWindowSize(window, &windowWidth, &windowHeight);

	// The title bar and the borders are outside the window's size: the whole frame is centered
	int left = 0, top = 0, right = 0, bottom = 0;
	glfwGetWindowFrameSize(window, &left, &top, &right, &bottom);

	const int frameWidth  = windowWidth  + left + right;
	const int frameHeight = windowHeight + top  + bottom;
	glfwSetWindowPos(window, areaX + (areaWidth - frameWidth) / 2 + left, areaY + (areaHeight - frameHeight) / 2 + top);
}

void GLFWWindowImplementation::Maximize()
{
	if (isFullscreen)
		return;

	// On Wayland, GLFW can request maximization in the initial xdg_toplevel
	// configure. Showing first can commit the old buffer with the new frame
	// dimensions, which Weston rejects when the client area shrinks.
	if (isShown || glfwGetPlatform() == GLFW_PLATFORM_WAYLAND)
		glfwMaximizeWindow(window);
	else
		isMaximizedWhenShown = true;
}

void GLFWWindowImplementation::Hide()
{
	glfwHideWindow(window);
}

void GLFWWindowImplementation::SetTitle(const std::string& newTitle)
{
	title = newTitle;
	glfwSetWindowTitle(window, title.c_str());
}

void GLFWWindowImplementation::SetVSync(bool enabled)
{
	isVSyncEnabled = enabled;
	glfwSwapInterval(enabled ? 1 : 0);
}

void GLFWWindowImplementation::SetFullscreen(bool enabled)
{
	if (enabled == isFullscreen)
		return;

	GLFWmonitor* monitor = glfwGetPrimaryMonitor();
	const GLFWvidmode* videoMode = monitor ? glfwGetVideoMode(monitor) : nullptr;

	if (enabled && !videoMode)
	{
		SUNTA_ENGINE_LOG_WARNING("Primary monitor not found, the window stays windowed");
		return;
	}

	if (enabled)
	{
		glfwGetWindowPos(window, &windowedX, &windowedY);
		glfwGetWindowSize(window, &windowedWidth, &windowedHeight);
		glfwSetWindowMonitor(window, monitor, 0, 0, videoMode->width, videoMode->height, videoMode->refreshRate);
	}
	else
	{
		glfwSetWindowMonitor(window, nullptr, windowedX, windowedY, windowedWidth, windowedHeight, GLFW_DONT_CARE);
	}

	isFullscreen = enabled;

	// Some systems forget the swap interval when the window changes its monitor
	SetVSync(isVSyncEnabled);

	// The resize callback reports the new size too, but not always before the caller reads it
	glfwGetFramebufferSize(window, &width, &height);
}

void GLFWWindowImplementation::OnEngineModeChanged(const EngineModeChangedEvent& event)
{
	bool shouldShow = (event.mode == EngineMode::Editor);
	EnableMouseCursor(shouldShow);
}


void GLFWWindowImplementation::SetDefaultIcon()
{
	const std::string engineLogoPath = VirtualFileSystem::Resolve(EngineAssets::App::EngineLogoPath);
	SetIcon(engineLogoPath);
}

bool GLFWWindowImplementation::SetIcon(const std::string& imagePath)
{
	GLFWimage icon;
	int channels = 0;

	stbi_set_flip_vertically_on_load(false);
	icon.pixels = stbi_load(imagePath.c_str(), &icon.width, &icon.height, &channels, 4);

	if (!icon.pixels)
	{
		SUNTA_ENGINE_LOG_WARNING("Failed to load Window icon from '{0}'", imagePath);
		return false;
	}

	glfwSetWindowIcon(window, 1, &icon);
	stbi_image_free(icon.pixels);

	SUNTA_ENGINE_LOG_INFO("Window icon successfully updated!");
	return true;
}

}
