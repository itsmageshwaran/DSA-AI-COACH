import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
from openai import RateLimitError, APITimeoutError, APIConnectionError
import httpx
from src.infrastructure.ai.gateway import ai_gateway, ServiceUnavailableException, StreamInterruptedException
from src.infrastructure.ai.schemas import LLMMessage, TaskType
from src.infrastructure.ai.circuit_breaker import breaker_registry, CircuitState, ProviderUnavailableException
from src.core.config.settings import settings

@pytest.fixture(autouse=True)
def reset_circuit_breakers():
    # Reset before each test
    for breaker in breaker_registry._breakers.values():
        breaker.state = CircuitState.CLOSED
        breaker.failure_count = 0
    yield

@pytest.mark.asyncio
async def test_t01_transient_502_retry():
    mock_provider = ai_gateway._providers["mock"]
    
    call_count = 0
    async def mock_generate(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            err = Exception("502 Bad Gateway")
            err.status_code = 502
            raise err
        return "success"
    
    with patch.object(mock_provider, 'generate', side_effect=mock_generate):
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            result = await ai_gateway._execute_with_resilience(mock_provider, mock_provider.generate, 15.0)
            assert result == "success"
            assert call_count == 2
            mock_sleep.assert_called_once()

@pytest.mark.asyncio
async def test_t02_429_retry_after():
    mock_provider = ai_gateway._providers["mock"]
    
    call_count = 0
    async def mock_generate(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            response = httpx.Response(status_code=429, headers={"Retry-After": "5"}, request=httpx.Request("GET", "http://test"))
            raise RateLimitError("Rate limited", response=response, body=None)
        return "success"
    
    with patch.object(mock_provider, 'generate', side_effect=mock_generate):
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            result = await ai_gateway._execute_with_resilience(mock_provider, mock_provider.generate, 15.0)
            assert result == "success"
            assert call_count == 2
            mock_sleep.assert_called_once_with(5.0)

@pytest.mark.asyncio
async def test_t03_permanent_401():
    mock_provider = ai_gateway._providers["mock"]
    
    call_count = 0
    async def mock_generate(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        err = Exception("401 Unauthorized")
        err.status_code = 401
        raise err
    
    with patch.object(mock_provider, 'generate', side_effect=mock_generate):
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            with pytest.raises(Exception) as excinfo:
                await ai_gateway._execute_with_resilience(mock_provider, mock_provider.generate, 15.0)
            assert call_count == 1
            mock_sleep.assert_not_called()
            assert excinfo.value.status_code == 401

@pytest.mark.asyncio
async def test_t04_connection_timeout():
    mock_provider = ai_gateway._providers["mock"]
    
    call_count = 0
    async def mock_generate(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise APITimeoutError(request=httpx.Request("GET", "http://test"))
        return "success"
    
    with patch.object(mock_provider, 'generate', side_effect=mock_generate):
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            result = await ai_gateway._execute_with_resilience(mock_provider, mock_provider.generate, 15.0)
            assert result == "success"
            assert call_count == 2
            mock_sleep.assert_called_once()

@pytest.mark.asyncio
async def test_t05_max_retry_exhaustion():
    mock_provider = ai_gateway._providers["mock"]
    
    call_count = 0
    async def mock_generate(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        err = Exception("502 Bad Gateway")
        err.status_code = 502
        raise err
    
    with patch.object(mock_provider, 'generate', side_effect=mock_generate):
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            with pytest.raises(Exception):
                await ai_gateway._execute_with_resilience(mock_provider, mock_provider.generate, 15.0)
            assert call_count == 4
            assert mock_sleep.call_count == 3

@pytest.mark.asyncio
async def test_t06_no_retry_mid_stream():
    mock_provider = ai_gateway._providers["mock"]
    
    async def mock_generate_stream(*args, **kwargs):
        yield "chunk 1"
        err = Exception("502 Bad Gateway")
        err.status_code = 502
        raise err

    with patch.object(mock_provider, 'generate_stream', side_effect=mock_generate_stream):
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            gen = ai_gateway.generate_stream(messages=[LLMMessage(role="user", content="test")])
            chunk = await gen.__anext__()
            assert chunk == "chunk 1"
            with pytest.raises(StreamInterruptedException):
                await gen.__anext__()
            mock_sleep.assert_not_called()

@pytest.mark.asyncio
async def test_t07_circuit_opening():
    mock_provider = ai_gateway._providers["mock"]
    breaker = breaker_registry.get_breaker(mock_provider.name)
    breaker.failure_threshold = 5

    async def mock_generate(*args, **kwargs):
        raise APITimeoutError(request=httpx.Request("GET", "http://test"))
    
    with patch.object(mock_provider, 'generate', side_effect=mock_generate):
        with patch('asyncio.sleep', new_callable=AsyncMock):
            with pytest.raises(Exception):
                await ai_gateway._execute_with_resilience(mock_provider, mock_provider.generate, 15.0)
            assert breaker.state == CircuitState.CLOSED
            
            with pytest.raises(ProviderUnavailableException):
                await ai_gateway._execute_with_resilience(mock_provider, mock_provider.generate, 15.0)

            assert breaker.state == CircuitState.OPEN

@pytest.mark.asyncio
async def test_t08_circuit_recovery():
    mock_provider = ai_gateway._providers["mock"]
    breaker = breaker_registry.get_breaker(mock_provider.name)
    breaker.state = CircuitState.OPEN
    breaker.last_failure_time = 0

    async def mock_generate(*args, **kwargs):
        return "success"
    
    with patch.object(mock_provider, 'generate', side_effect=mock_generate):
        result = await ai_gateway._execute_with_resilience(mock_provider, mock_provider.generate, 15.0)
        assert result == "success"
        assert breaker.state == CircuitState.CLOSED

@pytest.mark.asyncio
async def test_t09_provider_failover():
    nim_provider = ai_gateway._providers["nim"]
    
    async def mock_generate_nim(*args, **kwargs):
        err = Exception("500")
        err.status_code = 500
        raise err
        
    async def mock_generate_openai(*args, **kwargs):
        return "openai fallback success"
    
    with patch.object(nim_provider, 'generate', side_effect=mock_generate_nim):
        with patch.object(ai_gateway._providers["openai"], 'generate', side_effect=mock_generate_openai):
            with patch('asyncio.sleep', new_callable=AsyncMock):
                result = await ai_gateway.generate(messages=[], provider="nim")
                assert result == "openai fallback success"

@pytest.mark.asyncio
async def test_t10_prod_mock_rejection():
    with patch.object(settings, 'environment', 'production'):
        gateway_prod = __import__("src.infrastructure.ai.gateway", fromlist=["AIGateway"]).AIGateway()
        assert "mock" not in gateway_prod._providers
        with pytest.raises(ServiceUnavailableException):
            gateway_prod._providers = {}
            await gateway_prod.generate(messages=[], provider="mock")
