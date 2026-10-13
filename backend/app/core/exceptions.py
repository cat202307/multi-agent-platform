"""自定义业务异常。"""


class AppError(Exception):
    """业务异常基类。"""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


# ===== LLM =====
class LLMConfigurationError(AppError):
    """LLM 配置缺失（如未配置 API Key）。"""

    def __init__(self, message: str):
        super().__init__(message, status_code=503)


class LLMServiceError(AppError):
    """LLM 调用失败。"""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message, status_code=status_code)


class LLMTimeoutError(LLMServiceError):
    def __init__(self):
        super().__init__("大模型调用超时，请稍后重试。", status_code=504)


class LLMAuthenticationError(LLMServiceError):
    def __init__(self):
        super().__init__("大模型鉴权失败，请检查 API Key 是否正确。", status_code=502)


class LLMRateLimitError(LLMServiceError):
    def __init__(self):
        super().__init__("大模型请求过于频繁，已被限流，请稍后重试。", status_code=429)


# ===== Agent / 工作流 =====
class AgentError(AppError):
    """Agent 执行相关错误。"""

    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message, status_code=status_code)


class AgentMaxStepsError(AgentError):
    def __init__(self, max_steps: int):
        self.max_steps = max_steps
        super().__init__(
            f"已达到最大步数限制（{max_steps} 步），任务终止。",
            status_code=500,
        )


class AgentRepeatedToolCallError(AgentError):
    def __init__(self, tool_name: str):
        self.tool_name = tool_name
        super().__init__(
            f"检测到对工具 {tool_name} 的重复调用，已终止以避免死循环。",
            status_code=500,
        )


# ===== 工具 =====
class ToolError(AppError):
    """工具相关错误。"""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message, status_code=status_code)


class ToolNotFoundError(ToolError):
    def __init__(self, tool_name: str):
        self.tool_name = tool_name
        super().__init__(f"工具不存在：{tool_name}", status_code=404)


class ToolArgumentsError(ToolError):
    def __init__(self, message: str):
        super().__init__(message, status_code=422)


class ToolExecutionError(ToolError):
    def __init__(self, message: str):
        super().__init__(message, status_code=500)


# ===== 工作流 =====
class WorkflowError(AppError):
    """工作流编排 / 执行错误。"""

    def __init__(self, message: str):
        super().__init__(message, status_code=500)
