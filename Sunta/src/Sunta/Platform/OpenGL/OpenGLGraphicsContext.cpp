#include "OpenGLGraphicsContext.h"

#include <glad/glad.h>
#include <GLFW/glfw3.h>

#include "OpenGLUtilities.h"
#include "Renderer/RendererAPI.h"
#include "Core/FatalError.h"
#include "Core/Log.h"

namespace Sunta
{

// Static renderer caches can outlive the window. Its destruction already frees
// the GL objects and GLFW may unload the driver before the caches are destroyed.
static unsigned int liveContexts = 0;

bool OpenGLGraphicsContext::HasCurrentContext()
{
	return liveContexts != 0 && glfwGetCurrentContext() != nullptr;
}

OpenGLGraphicsContext::OpenGLGraphicsContext(GLFWwindow* window)
	: window(window)
{
	++liveContexts;
}

OpenGLGraphicsContext::~OpenGLGraphicsContext()
{
	--liveContexts;
}

void OpenGLGraphicsContext::Configure()
{
	const auto& config = RendererAPI::GetConfig();

	glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, config.OpenGLMajor);
	glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, config.OpenGLMinor);
	glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);

	// We need to add this for GLFW on Mac
#if defined(SUNTA_PLATFORM_MAC)
	glfwWindowHint(GLFW_OPENGL_FORWARD_COMPAT, GL_TRUE);
#endif

}

void OpenGLGraphicsContext::Init()
{
	glfwMakeContextCurrent(window);

	if (!gladLoadGLLoader((GLADloadproc)glfwGetProcAddress))
		FatalError::Report("Couldn't load OpenGL. The graphics card or its driver may be too old, try updating the graphics driver.");

	SUNTA_ENGINE_LOG_INFO("OpenGL Version: {}", glGetString(GL_VERSION));

	GLCall(glEnable(GL_DEPTH_TEST));
}

void OpenGLGraphicsContext::SwapBuffers()
{
	glfwSwapBuffers(window);
}

void OpenGLGraphicsContext::MakeContextCurrent()
{
	glfwMakeContextCurrent(window);
}

}