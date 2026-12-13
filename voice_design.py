import re

from .nodes import (
    _VisionRuntime,
    _clean_output,
    _language_models,
    _tensor_to_data_url,
    _vision_models,
)


VOICE_DESIGN_SYSTEM = """你是角色音色设计师。根据用户描述和可选人物图像，设计角色怎么说话。只输出一行可直接用于 seed-audio 的 [说话人：…]，不要标题、解释、代码块、台词、环境音或配乐。

必须自然地写全八项：①明确年龄（如二十六七岁）；②性别与一句人设；③音区（主要通过年龄设定）；④两到三个音色词；⑤气息或共鸣；⑥语速与停顿；⑦情绪与尾音；⑧距离感与口音。不要在成品里写“音色词：”“气息或共鸣：”等槽位标签。只有用户明确指定时长时，才在末尾写时长目标；否则绝不添加秒数。图片只用来推断人物设定，不能据此断言真实年龄或身份；不明确的特征用中性人设措辞。

看图时分别考虑年龄感、服饰与时代、环境、表情、材质配饰、光线色调。古典服饰可让句间留停顿；夜、水、薄纱可增加气息感；含笑可让收尾略带笑意；怅然可让尾音轻轻下坠；厚重饰物意味着清晰与分量，不意味着喊叫。

避免“字正腔圆”“像念白一样”“越紧凑越好”“尾音上挑”“加重、下沉、用力”等使声音变成播报腔、急促或过度表演的写法。不要编写任何台词。"""


class QwenVoiceDesign:
    @classmethod
    def INPUT_TYPES(cls):
        models = [name for name in _language_models() if re.search(r"qwen3[.\-_][5-9]", name, re.I)]
        projectors = [name for name in _vision_models() if re.search(r"qwen3[.\-_][5-9]", name, re.I)]
        preferred_model = next((name for name in models if "qwen3.5-9b" in name.lower()), models[0] if models else "未找到 Qwen3.5/3.8 GGUF")
        preferred_projector = next((name for name in projectors if "qwen3.5-9b" in name.lower()), projectors[0] if projectors else "未找到 Qwen 视觉投影")
        return {
            "required": {
                "角色描述": ("STRING", {"default": "", "multiline": True, "placeholder": "描述角色、场景或目标声音；也可只连接人物图像"}),
                "语言模型": (models or [preferred_model], {"default": preferred_model}),
                "视觉投影": (projectors or [preferred_projector], {"default": preferred_projector}),
                "GPU卸载层数": ("INT", {"default": -1, "min": -1, "max": 999}),
                "生成后卸载模型": ("BOOLEAN", {"default": True}),
            },
            "optional": {"人物图像": ("IMAGE",)},
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("音色提示词",)
    FUNCTION = "design"
    CATEGORY = "LittleAi ToolBox"
    DESCRIPTION = "Use a local Qwen GGUF model to design one seed-audio speaker prompt from text or an image."

    def design(self, 角色描述, 语言模型, 视觉投影, GPU卸载层数, 生成后卸载模型, 人物图像=None):
        description = 角色描述.strip()
        if not description and 人物图像 is None:
            raise ValueError("请输入角色描述或连接人物图像。")
        if 语言模型.startswith("未找到") or 视觉投影.startswith("未找到"):
            raise FileNotFoundError("请将 Qwen3.5/3.8 GGUF 和对应的 mmproj 放入已注册的 models/LLM 路径。")

        content = [{"type": "text", "text": description or "请根据人物图像设计音色。"}]
        if 人物图像 is not None:
            content.append({"type": "image_url", "image_url": {"url": _tensor_to_data_url(人物图像)}})

        llm = _VisionRuntime.ensure(语言模型, 视觉投影, GPU卸载层数, 4096, False)
        try:
            response = llm.create_chat_completion(
                messages=[{"role": "system", "content": VOICE_DESIGN_SYSTEM}, {"role": "user", "content": content}],
                max_tokens=450,
                temperature=0.5,
                top_p=0.9,
                stream=False,
            )
            raw = _clean_output(response["choices"][0]["message"]["content"])
            match = re.search(r"\[说话人[：:]\s*(.*?)\]", raw, re.S)
            if not match:
                raise RuntimeError(f"Qwen 未返回 [说话人：…] 音色提示词：{raw[:200]}")
            prompt = " ".join(match.group(1).split())
            if not re.search(r"\d+\s*(?:秒|分钟)|[一二三四五六七八九十两]+\s*(?:秒|分钟)", description):
                prompt = re.sub(r"[，,；;。]\s*(?:整段话|全段|总时长|时长目标)[^，,；;。]*?(?:秒|分钟)[^，,；;。]*$", "", prompt)
            return (f"[说话人：{prompt}]",)
        finally:
            if 生成后卸载模型:
                _VisionRuntime.close()
