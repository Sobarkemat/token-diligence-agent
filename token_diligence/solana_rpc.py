"""Solana JSON-RPC reads (no key): mint/freeze authority, supply, holders.

Endpoints are tried in order with retries; if all fail the caller gets None
and reports the data as unavailable instead of inventing it.
"""

import base64
import json
import os
import struct
import time

import requests

from .util import USER_AGENT, b58encode

DEFAULT_ENDPOINTS = [
    "https://api.mainnet-beta.solana.com",
    "https://solana.publicnode.com",
]

# SPL Token Mint account layout (82 bytes):
#   mint_authority: COption<Pubkey>  (u32 flag + 32 bytes)
#   supply:         u64 LE
#   decimals:       u8
#   is_initialized: u8
#   freeze_authority: COption<Pubkey> (u32 flag + 32 bytes)


def parse_mint_account(data_b64):
    raw = base64.b64decode(data_b64)
    if len(raw) < 82:
        return None
    mint_flag = struct.unpack_from("<I", raw, 0)[0]
    mint_auth = b58encode(raw[4:36]) if mint_flag == 1 else None
    supply = struct.unpack_from("<Q", raw, 36)[0]
    decimals = raw[44]
    freeze_flag = struct.unpack_from("<I", raw, 46)[0]
    freeze_auth = b58encode(raw[50:82]) if freeze_flag == 1 else None
    return {
        "mint_authority": mint_auth,
        "freeze_authority": freeze_auth,
        "supply_raw": supply,
        "decimals": decimals,
    }


class SolanaRPC:
    def __init__(self, endpoints=None):
        env = os.environ.get("SOLANA_RPC_URLS", "")
        if endpoints:
            self.endpoints = endpoints
        elif env:
            self.endpoints = [u.strip() for u in env.split(",") if u.strip()]
        else:
            self.endpoints = list(DEFAULT_ENDPOINTS)
        self._req_id = 0

    def _call(self, method, params, timeout=(5, 10)):
        body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        last_err = None
        for url in self.endpoints:
            for attempt in range(2):
                try:
                    r = requests.post(
                        url,
                        json=body,
                        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
                        timeout=timeout,
                    )
                    if r.status_code == 429:
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    r.raise_for_status()
                    payload = r.json()
                    if "error" in payload:
                        last_err = payload["error"]
                        break  # bad params etc. — retrying won't help
                    return payload.get("result")
                except Exception as e:  # noqa: BLE001
                    last_err = e
                    time.sleep(1.0 * (attempt + 1))
        import sys

        print(f"[warn] Solana RPC {method} failed on all endpoints: {last_err}", file=sys.stderr)
        return None

    def get_mint_info(self, mint):
        result = self._call("getAccountInfo", [mint, {"encoding": "base64"}])
        if not result or not result.get("value"):
            return None
        data = result["value"].get("data")
        if not data:
            return None
        return parse_mint_account(data[0])

    def get_token_supply(self, mint):
        result = self._call("getTokenSupply", [mint])
        if not result:
            return None
        value = result.get("value") or {}
        return {
            "amount": value.get("amount"),
            "decimals": value.get("decimals"),
            "ui_amount": value.get("uiAmount"),
            "ui_amount_string": value.get("uiAmountString"),
        }

    def get_largest_accounts(self, mint, limit=20):
        result = self._call("getTokenLargestAccounts", [mint])
        if not result:
            return []
        return (result.get("value") or [])[:limit]
