#include "Core/SuntaPreCompiled.h"
#include "OpenGLTexture.h"
#include "OpenGLGraphicsContext.h"

#include <glad/glad.h>

#include "stb/stb_image.h"
#include "Core/Log.h"
#include "OpenGLUtilities.h"

namespace Sunta
{
OpenGLTexture::OpenGLTexture(const std::string& filepath, bool flip, bool isPixelArt)
	: Texture(filepath, flip)
	, id(0)
	, data(nullptr)
	, width(0)
	, height(0)
	, nrChannels(0)
{
	stbi_set_flip_vertically_on_load(flip);
	data = stbi_load(filepath.c_str(), &width, &height, &nrChannels, 0);
	if (!data)
	{
		SUNTA_ENGINE_LOG_ERROR("ERROR: COULDN'T LOAD TEXTURE: {}", filepath);
		return;
	}
	unsigned int openGLFormat = GL_RGB8;
	unsigned int imageFormat  = GL_RGB;
	if (nrChannels == 4)
	{
		openGLFormat = GL_RGBA8;
		imageFormat  = GL_RGBA;
	}

	GLCall(glGenTextures(1, &id));
	GLCall(glBindTexture(GL_TEXTURE_2D, id));

	GLCall(glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT));
	GLCall(glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT));

	unsigned int minFilter = isPixelArt ? GL_NEAREST : GL_LINEAR_MIPMAP_LINEAR;
	unsigned int magFilter = isPixelArt ? GL_NEAREST : GL_LINEAR;

	GLCall(glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, minFilter));
	GLCall(glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, magFilter));

	GLCall(glTexImage2D(GL_TEXTURE_2D, 0, openGLFormat, width, height, 0, imageFormat, GL_UNSIGNED_BYTE, data));
	GLCall(glGenerateMipmap(GL_TEXTURE_2D));
	stbi_image_free(data);
}

OpenGLTexture::OpenGLTexture(int width, int height, const unsigned char* rgbaPixels, bool isPixelArt)
	: Texture("")
	, id(0)
	, data(nullptr)
	, width(width)
	, height(height)
	, nrChannels(4)
{
	GLCall(glGenTextures(1, &id));
	GLCall(glBindTexture(GL_TEXTURE_2D, id));

	GLCall(glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE));
	GLCall(glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE));
	const GLint filter = isPixelArt ? GL_NEAREST : GL_LINEAR;
	GLCall(glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, filter));
	GLCall(glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, filter));

	GLCall(glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, width, height, 0, GL_RGBA, GL_UNSIGNED_BYTE, rgbaPixels));
}

OpenGLTexture::~OpenGLTexture()
{
	if (!OpenGLGraphicsContext::HasCurrentContext())
		return;

	GLCall(glDeleteTextures(1, &id));
}

void OpenGLTexture::SetPixels(const unsigned char* rgbaPixels)
{
	GLCall(glBindTexture(GL_TEXTURE_2D, id));
	GLCall(glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, width, height, GL_RGBA, GL_UNSIGNED_BYTE, rgbaPixels));
}

void OpenGLTexture::Bind(unsigned int slot) const
{
	GLCall(glActiveTexture(GL_TEXTURE0 + slot));
	GLCall(glBindTexture(GL_TEXTURE_2D, id));
}

void OpenGLTexture::Unbind() const
{
	GLCall(glBindTexture(GL_TEXTURE_2D, 0));
}

}
