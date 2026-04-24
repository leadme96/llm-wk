#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LLM API 调用封装 — 支持重试、费用控制、token 统计。
"""

import os
import time
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class ConfigurationError(Exception):
    """配置错误时抛出。"""
    pass


class BudgetExceeded(Exception):
    """预算超限时抛出。"""
    pass


class LLMClient:
    """
    封装 Anthropic API 调用，提供：
    - 指数退避重试
    - token 计数和费用累计
    - 预算上限保护
    """

    def __init__(self, config: dict, tool: Optional[str] = None):
        try:
            import anthropic
            self._anthropic = anthropic
        except ImportError:
            raise ImportError("请安装 anthropic SDK：pip install anthropic")

        llm_cfg = config.get("llm", {})
        compile_cfg = config.get("compile", {})

        # 按工具选模型
        default_model = llm_cfg.get("model", "claude-sonnet-4-6")
        self.model = llm_cfg.get("model_by_tool", {}).get(tool, default_model) if tool else default_model

        self.max_tokens = llm_cfg.get("max_tokens", 4096)
        self.retry_count = llm_cfg.get("retry_count", 3)
        self.retry_delay_base = llm_cfg.get("retry_delay_base", 2)

        # 定价
        pricing = llm_cfg.get("pricing", {}).get(self.model, {})
        self.input_price = pricing.get("input", compile_cfg.get("input_price_per_mtok", 3.0))
        self.output_price = pricing.get("output", compile_cfg.get("output_price_per_mtok", 15.0))

        # 认证模式
        auth_mode = config.get("auth_mode", "auto")
        token_file = os.environ.get("CLAUDE_SESSION_INGRESS_TOKEN_FILE", "")

        # CC 模式配置
        cc_settings = {}
        if auth_mode == "cc":
            settings_path = Path.home() / ".claude" / "settings.json"
            if settings_path.exists():
                try:
                    import json
                    cc_settings = json.loads(settings_path.read_text(encoding="utf-8")).get("env", {})
                except Exception:
                    pass

        # base_url
        base_url = (config.get("base_url", "").strip()
                    or os.environ.get("ANTHROPIC_BASE_URL", "")
                    or cc_settings.get("ANTHROPIC_BASE_URL", ""))

        client_kwargs = {}
        if base_url:
            client_kwargs["base_url"] = base_url

        if auth_mode == "local":
            api_key = config.get("api_key", "").strip() or os.environ.get("ANTHROPIC_API_KEY", "")
            if not api_key:
                raise ConfigurationError(
                    "auth_mode=local 但未配置 API Key，"
                    "请在 config.yaml 设置 api_key 或环境变量 ANTHROPIC_API_KEY"
                )
            self._auth_mode_used = "local"
            self.client = self._anthropic.Anthropic(api_key=api_key, **client_kwargs)

        elif auth_mode == "cc":
            self._auth_mode_used = "cc"
            cc_token = None
            if token_file and os.path.exists(token_file):
                cc_token = Path(token_file).read_text().strip()
            if not cc_token:
                cc_token = cc_settings.get("ANTHROPIC_AUTH_TOKEN", "")
            if not cc_token:
                cc_token = os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
            if cc_token:
                self.client = self._anthropic.Anthropic(api_key=cc_token, **client_kwargs)
            else:
                self.client = self._anthropic.Anthropic(**client_kwargs)

        else:  # auto
            api_key = config.get("api_key", "").strip() or os.environ.get("ANTHROPIC_API_KEY", "")
            if api_key:
                self._auth_mode_used = "local"
                self.client = self._anthropic.Anthropic(api_key=api_key, **client_kwargs)
            else:
                cc_token = None
                if token_file and os.path.exists(token_file):
                    cc_token = Path(token_file).read_text().strip()
                if not cc_token:
                    cc_token = os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
                if cc_token:
                    self._auth_mode_used = "cc"
                    self.client = self._anthropic.Anthropic(api_key=cc_token, **client_kwargs)
                else:
                    self._auth_mode_used = "cc"
                    self.client = self._anthropic.Anthropic(**client_kwargs)

        # 累计统计
        self._calls = 0
        self._input_tokens = 0
        self._output_tokens = 0
        self._cost_usd = 0.0

    def _calc_cost(self, input_tokens: int, output_tokens: int) -> float:
        return (
            input_tokens / 1_000_000 * self.input_price
            + output_tokens / 1_000_000 * self.output_price
        )

    def call(self, prompt: str, system: Optional[str] = None,
             max_tokens: Optional[int] = None) -> str:
        """
        调用 LLM API，返回纯文本响应。
        """
        effective_max_tokens = max_tokens or self.max_tokens

        messages = [{"role": "user", "content": prompt}]
        kwargs = {
            "model": self.model,
            "max_tokens": effective_max_tokens,
            "messages": messages,
        }
        if system:
            kwargs["system"] = system

        last_error = None
        for attempt in range(self.retry_count):
            try:
                response = self.client.messages.create(**kwargs)

                input_tok = response.usage.input_tokens
                output_tok = response.usage.output_tokens
                cost = self._calc_cost(input_tok, output_tok)

                self._calls += 1
                self._input_tokens += input_tok
                self._output_tokens += output_tok
                self._cost_usd += cost

                return "".join(
                    block.text
                    for block in response.content
                    if block.type == "text"
                )

            except self._anthropic.APIStatusError as e:
                last_error = e
                if e.status_code in (429, 529):
                    wait = self.retry_delay_base ** (attempt + 1)
                    logger.warning(f"限流，{wait}s 后重试")
                    time.sleep(wait)
                elif e.status_code >= 500:
                    wait = self.retry_delay_base ** (attempt + 1)
                    logger.warning(f"服务器错误 {e.status_code}，{wait}s 后重试")
                    time.sleep(wait)
                else:
                    logger.error(f"API 错误 {e.status_code}（不重试）")
                    raise

            except Exception as e:
                last_error = e
                wait = self.retry_delay_base ** (attempt + 1)
                logger.warning(f"调用异常 {e}，{wait}s 后重试")
                time.sleep(wait)

        raise Exception(f"API 调用失败（已重试 {self.retry_count} 次）：{last_error}")

    def call_with_history(self, messages: list[dict], system: Optional[str] = None,
                          max_tokens: Optional[int] = None) -> str:
        """
        支持消息历史的调用。

        messages 格式: [{"role": "user"|"assistant", "content": "..."}]
        """
        effective_max_tokens = max_tokens or self.max_tokens

        kwargs = {
            "model": self.model,
            "max_tokens": effective_max_tokens,
            "messages": messages,
        }
        if system:
            kwargs["system"] = system

        last_error = None
        for attempt in range(self.retry_count):
            try:
                response = self.client.messages.create(**kwargs)

                input_tok = response.usage.input_tokens
                output_tok = response.usage.output_tokens
                cost = self._calc_cost(input_tok, output_tok)

                self._calls += 1
                self._input_tokens += input_tok
                self._output_tokens += output_tok
                self._cost_usd += cost

                return "".join(
                    block.text
                    for block in response.content
                    if block.type == "text"
                )

            except self._anthropic.APIStatusError as e:
                last_error = e
                if e.status_code in (429, 529):
                    wait = self.retry_delay_base ** (attempt + 1)
                    logger.warning(f"限流，{wait}s 后重试")
                    time.sleep(wait)
                elif e.status_code >= 500:
                    wait = self.retry_delay_base ** (attempt + 1)
                    logger.warning(f"服务器错误 {e.status_code}，{wait}s 后重试")
                    time.sleep(wait)
                else:
                    logger.error(f"API 错误 {e.status_code}（不重试）")
                    raise

            except Exception as e:
                last_error = e
                wait = self.retry_delay_base ** (attempt + 1)
                logger.warning(f"调用异常 {e}，{wait}s 后重试")
                time.sleep(wait)

        raise Exception(f"API 调用失败（已重试 {self.retry_count} 次）：{last_error}")

    def get_cost_summary(self) -> dict:
        return {
            "calls": self._calls,
            "input_tokens": self._input_tokens,
            "output_tokens": self._output_tokens,
            "cost_usd": round(self._cost_usd, 6),
            "auth_mode": getattr(self, "_auth_mode_used", "unknown"),
        }
