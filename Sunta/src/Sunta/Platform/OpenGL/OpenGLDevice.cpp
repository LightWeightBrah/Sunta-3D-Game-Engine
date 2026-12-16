#include "Sunta/Core/SuntaPreCompiled.h"
#include "OpenGLDevice.h"

#include <glad/glad.h>

#include "OpenGLTexture.h"
#include "OpenGLCubemap.h"
#include "OpenGLFramebuffer.h"
#include "OpenGLShader.h"
#include "OpenGLVertexArray.h"
#include "OpenGLVertexBuffer.h"
#include "OpenGLElementBuffer.h"
#include "OpenGLUtilities.h"

namespace Sunta
{

void OpenGLDevice::Clear(float r, float g, float b, float a)
{
	GLCall(glClearColor(r, g, b, a));
	GLCall(glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT));
}

void OpenGLDevice::SetViewport(int x, int y, int width, int height)
{
	GLCall(glViewport(x, y, width, height));
}

void OpenGLDevice::SetLineWidth(float width)
{
	GLCall(glLineWidth(width));
}

void OpenGLDevice::SetDepthTest(bool isEnabled)
{
	// Braces: GLCall is a few statements in Debug
	if (isEnabled)
	{
		GLCall(glEnable(GL_DEPTH_TEST));
	}
	else
	{
		GLCall(glDisable(GL_DEPTH_TEST));
	}
}

void OpenGLDevice::SetAlphaBlending(bool isEnabled)
{
	if (!isEnabled)
	{
		GLCall(glDisable(GL_BLEND));
		return;
	}

	GLCall(glEnable(GL_BLEND));
	GLCall(glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA));
}

void OpenGLDevice::SetAdditiveBlending(bool isEnabled)
{
	if (!isEnabled)
	{
		GLCall(glDisable(GL_BLEND));
		return;
	}

	GLCall(glEnable(GL_BLEND));
	GLCall(glBlendFunc(GL_SRC_ALPHA, GL_ONE));
}

void OpenGLDevice::SetDepthWrite(bool isEnabled)
{
	GLCall(glDepthMask(isEnabled ? GL_TRUE : GL_FALSE));
}

void OpenGLDevice::SetBackFacesOnly(bool isEnabled)
{
	if (isEnabled)
	{
		GLCall(glEnable(GL_CULL_FACE));
		GLCall(glCullFace(GL_FRONT));
	}
	else
	{
		GLCall(glDisable(GL_CULL_FACE));
	}
}

void OpenGLDevice::SetPolygonOffset(bool isEnabled, float factor, float units)
{
	if (!isEnabled)
	{
		GLCall(glDisable(GL_POLYGON_OFFSET_FILL));
		return;
	}

	GLCall(glEnable(GL_POLYGON_OFFSET_FILL));
	GLCall(glPolygonOffset(factor, units));
}

void OpenGLDevice::DrawElements(const VertexArray& vertexArray)
{
	vertexArray.Bind();
	unsigned int count = vertexArray.GetElementBuffer()->GetCount();
	GLCall(glDrawElements(GL_TRIANGLES, count, GL_UNSIGNED_INT, 0));
}

void OpenGLDevice::DrawElementsInstanced(const VertexArray& vertexArray, unsigned int instanceCount)
{
	if (instanceCount == 0)
		return;

	vertexArray.Bind();
	unsigned int count = vertexArray.GetElementBuffer()->GetCount();
	GLCall(glDrawElementsInstanced(GL_TRIANGLES, count, GL_UNSIGNED_INT, 0, instanceCount));
}

void OpenGLDevice::DrawLines(const VertexArray& vertexArray)
{
	vertexArray.Bind();
	unsigned int count = vertexArray.GetElementBuffer()->GetCount();
	GLCall(glDrawElements(GL_LINES, count, GL_UNSIGNED_INT, 0));
}

std::shared_ptr<VertexBuffer> OpenGLDevice::CreateVertexBuffer(const BufferDescriptor& descriptor)
{
	return std::make_shared<OpenGLVertexBuffer>(descriptor);
}

std::shared_ptr<ElementBuffer> OpenGLDevice::CreateElementBuffer(const BufferDescriptor& descriptor)
{
	// Make sure you create OpenGLElementBuffer only after binding VAO
	// VAO stores Element Buffer

	return std::make_shared<OpenGLElementBuffer>(descriptor);
}

std::shared_ptr<VertexArray> OpenGLDevice::CreateVertexArray()
{
	return std::make_shared<OpenGLVertexArray>();
}

std::shared_ptr<Texture> OpenGLDevice::CreateTexture(const std::string& filepath, bool flip, bool isPixelArt)
{
	return std::make_shared<OpenGLTexture>(filepath, flip, isPixelArt);
}

std::shared_ptr<Texture> OpenGLDevice::CreateTexture(int width, int height, const unsigned char* rgbaPixels, bool isPixelArt)
{
	return std::make_shared<OpenGLTexture>(width, height, rgbaPixels, isPixelArt);
}

std::shared_ptr<Shader> OpenGLDevice::CreateShader(const std::string& filepath)
{
	return std::make_shared<OpenGLShader>(filepath);
}

std::shared_ptr<Cubemap> OpenGLDevice::CreateCubemap(const std::string& folder)
{
	return std::make_shared<OpenGLCubemap>(folder);
}

std::shared_ptr<Framebuffer> OpenGLDevice::CreateFramebuffer(const FramebufferSpecification& specification)
{
	return std::make_shared<OpenGLFramebuffer>(specification);
}

}