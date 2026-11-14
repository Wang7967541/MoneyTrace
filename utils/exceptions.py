class BillParseError(Exception):
    """账单解析失败异常"""
    pass

class DBError(Exception):
    """数据库操作失败异常"""
    pass

class AIError(Exception):
    """AI 配置或模型请求失败异常"""
    pass
