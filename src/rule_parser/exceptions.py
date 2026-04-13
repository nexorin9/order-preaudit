"""规则解析异常类"""


class RuleParseError(Exception):
    """规则解析错误基类"""
    pass


class InvalidRuleFormatError(RuleParseError):
    """规则格式无效"""
    pass


class RuleFileNotFoundError(RuleParseError):
    """规则文件不存在"""
    pass


class UnsupportedRuleTypeError(RuleParseError):
    """不支持的规则类型"""
    pass


class RuleValidationError(RuleParseError):
    """规则验证失败"""
    pass