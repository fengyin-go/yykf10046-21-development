"""业务路由汇总：所有模块共用一套资源路由，取样凭据使用独立路由。"""
from __future__ import annotations

from app.routers import resource, sampling

ROUTERS = [sampling, resource]
