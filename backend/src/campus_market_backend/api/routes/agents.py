from fastapi import APIRouter

from campus_market_backend.schemas.agent import AgentInfo
from campus_market_backend.schemas.common import ApiResponse
from campus_market_backend.services import agent_registry

router = APIRouter()


@router.get("", response_model=ApiResponse[list[AgentInfo]])
def list_agents() -> ApiResponse[list[AgentInfo]]:
    return ApiResponse(data=agent_registry.list_agents())
