#!/usr/bin/env python3
"""
Odoo MCP Server - JSON-RPC Integration for Digital FTE

Provides tools for interacting with Odoo Community Edition:
- list_customers: Get customer list
- get_open_invoices: Get unpaid invoices
- get_overdue_invoices: Get past-due invoices
- create_invoice: Create customer invoice
- create_payment: Record payment
- get_account_balances: Get account balances

Uses Odoo's JSON-RPC API at /jsonrpc endpoint.
"""

import json
import logging
import os
import random
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from dotenv import load_dotenv

load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("odoo-mcp")


class OdooClient:
    """Odoo JSON-RPC API client."""

    def __init__(
        self,
        host: str = None,
        port: int = None,
        database: str = None,
        user: str = None,
        password: str = None
    ):
        self.host = host or os.getenv("ODOO_HOST", "localhost")
        self.port = port or int(os.getenv("ODOO_PORT", "8069"))
        self.database = database or os.getenv("ODOO_DB", "odoo")
        self.user = user or os.getenv("ODOO_USER", "admin")
        self.password = password or os.getenv("ODOO_PASSWORD", "admin")
        self.url = f"http://{self.host}:{self.port}/jsonrpc"
        self.uid = None

    def _json_rpc(self, method: str, params: dict) -> Any:
        """Execute a JSON-RPC call."""
        data = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
            "id": random.randint(0, 1000000000),
        }
        req = urllib.request.Request(
            url=self.url,
            data=json.dumps(data).encode('utf-8'),
            headers={"Content-Type": "application/json"},
        )
        try:
            response = urllib.request.urlopen(req, timeout=30)
            reply = json.loads(response.read().decode("utf-8"))
            if reply.get("error"):
                raise Exception(f"Odoo error: {reply['error']}")
            return reply.get("result")
        except urllib.error.URLError as e:
            raise Exception(f"Connection failed: {e}")

    def _call(self, service: str, method: str, *args) -> Any:
        """Call an Odoo service method."""
        return self._json_rpc("call", {
            "service": service,
            "method": method,
            "args": list(args)
        })

    def login(self) -> int:
        """Authenticate and return user ID."""
        self.uid = self._call("common", "login", self.database, self.user, self.password)
        if not self.uid:
            raise Exception("Login failed - check credentials")
        logger.info(f"Logged in as user ID: {self.uid}")
        return self.uid

    def execute(self, model: str, method: str, *args, **kwargs) -> Any:
        """Execute a model method."""
        if not self.uid:
            self.login()
        return self._call(
            "object", "execute_kw",
            self.database, self.uid, self.password,
            model, method, list(args), kwargs
        )

    # === Customer Methods ===

    def list_customers(self, limit: int = 100) -> list:
        """Get all customers."""
        return self.execute(
            "res.partner", "search_read",
            [["customer_rank", ">", 0]],
            fields=["id", "name", "email", "phone", "city", "country_id"],
            limit=limit
        )

    def create_customer(self, name: str, email: str = None, phone: str = None) -> int:
        """Create a new customer."""
        data = {
            "name": name,
            "is_company": True,
            "customer_rank": 1,
        }
        if email:
            data["email"] = email
        if phone:
            data["phone"] = phone
        return self.execute("res.partner", "create", data)

    # === Invoice Methods ===

    def get_open_invoices(self) -> list:
        """Get all unpaid customer invoices."""
        return self.execute(
            "account.move", "search_read",
            [
                ["move_type", "=", "out_invoice"],
                ["state", "=", "posted"],
                ["payment_state", "!=", "paid"]
            ],
            fields=["name", "partner_id", "invoice_date", "invoice_date_due",
                    "amount_total", "amount_residual", "payment_state", "ref"]
        )

    def get_overdue_invoices(self) -> list:
        """Get overdue invoices."""
        today = date.today().isoformat()
        return self.execute(
            "account.move", "search_read",
            [
                ["move_type", "=", "out_invoice"],
                ["state", "=", "posted"],
                ["payment_state", "!=", "paid"],
                ["invoice_date_due", "<", today]
            ],
            fields=["name", "partner_id", "invoice_date_due", "amount_residual",
                    "amount_total", "ref"]
        )

    def create_invoice(
        self,
        partner_id: int,
        lines: list,
        invoice_date: str = None,
        due_date: str = None,
        reference: str = None
    ) -> int:
        """
        Create a customer invoice.

        Args:
            partner_id: Customer ID
            lines: List of line items [{"name": "Service", "quantity": 1, "price_unit": 100}, ...]
            invoice_date: Invoice date (YYYY-MM-DD)
            due_date: Due date (YYYY-MM-DD)
            reference: Invoice reference

        Returns:
            Invoice ID
        """
        data = {
            "move_type": "out_invoice",
            "partner_id": partner_id,
            "invoice_date": invoice_date or date.today().isoformat(),
            "invoice_line_ids": [(0, 0, line) for line in lines]
        }
        if due_date:
            data["invoice_date_due"] = due_date
        if reference:
            data["ref"] = reference
        return self.execute("account.move", "create", data)

    def post_invoice(self, invoice_id: int) -> bool:
        """Post/validate an invoice."""
        self.execute("account.move", "action_post", [invoice_id])
        return True

    def get_invoice(self, invoice_id: int) -> dict:
        """Get invoice details."""
        invoices = self.execute(
            "account.move", "search_read",
            [["id", "=", invoice_id]],
            fields=["name", "partner_id", "invoice_date", "invoice_date_due",
                    "amount_total", "amount_residual", "payment_state", "state", "ref"]
        )
        return invoices[0] if invoices else None

    # === Payment Methods ===

    def create_payment(
        self,
        partner_id: int,
        amount: float,
        journal_id: int = None,
        payment_type: str = "inbound",
        partner_type: str = "customer",
        reference: str = None
    ) -> int:
        """
        Create and post a payment.

        Args:
            partner_id: Partner ID
            amount: Payment amount
            journal_id: Bank/Cash journal ID (auto-detected if not provided)
            payment_type: "inbound" (receiving) or "outbound" (paying)
            partner_type: "customer" or "supplier"
            reference: Payment reference

        Returns:
            Payment ID
        """
        # Auto-detect bank journal if not provided
        if not journal_id:
            journals = self.execute(
                "account.journal", "search_read",
                [["type", "in", ["bank", "cash"]]],
                fields=["id", "name"],
                limit=1
            )
            if journals:
                journal_id = journals[0]["id"]
            else:
                raise Exception("No bank/cash journal found")

        data = {
            "payment_type": payment_type,
            "partner_type": partner_type,
            "partner_id": partner_id,
            "amount": amount,
            "date": date.today().isoformat(),
            "journal_id": journal_id,
        }
        if reference:
            data["ref"] = reference

        payment_id = self.execute("account.payment", "create", data)
        self.execute("account.payment", "action_post", [payment_id])
        return payment_id

    # === Account Methods ===

    def get_bank_journals(self) -> list:
        """Get bank/cash journals."""
        return self.execute(
            "account.journal", "search_read",
            [["type", "in", ["bank", "cash"]]],
            fields=["id", "name", "type", "default_account_id"]
        )

    def get_account_balances(self) -> list:
        """Get account balances from posted entries."""
        return self.execute(
            "account.move.line", "read_group",
            [["parent_state", "=", "posted"]],
            ["account_id", "debit:sum", "credit:sum", "balance:sum"],
            ["account_id"]
        )


# === MCP Server Implementation ===

class MCPServer:
    """MCP Server for Odoo integration."""

    def __init__(self):
        self.client = None
        self.tools = {
            "list_customers": self.tool_list_customers,
            "get_open_invoices": self.tool_get_open_invoices,
            "get_overdue_invoices": self.tool_get_overdue_invoices,
            "create_invoice": self.tool_create_invoice,
            "create_payment": self.tool_create_payment,
            "get_account_balances": self.tool_get_account_balances,
        }

    def _ensure_client(self):
        """Ensure Odoo client is connected."""
        if self.client is None:
            self.client = OdooClient()
            self.client.login()

    def handle_request(self, request: dict) -> dict:
        """Handle an MCP request."""
        method = request.get("method")
        params = request.get("params", {})
        req_id = request.get("id")

        try:
            if method == "initialize":
                return self._handle_initialize(req_id, params)
            elif method == "tools/list":
                return self._handle_tools_list(req_id)
            elif method == "tools/call":
                return self._handle_tools_call(req_id, params)
            else:
                return self._error_response(req_id, -32601, f"Method not found: {method}")
        except Exception as e:
            logger.error(f"Error handling request: {e}")
            return self._error_response(req_id, -32603, str(e))

    def _handle_initialize(self, req_id: int, params: dict) -> dict:
        """Handle initialize request."""
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {}
                },
                "serverInfo": {
                    "name": "odoo-mcp",
                    "version": "1.0.0"
                }
            }
        }

    def _handle_tools_list(self, req_id: int) -> dict:
        """Handle tools/list request."""
        tools = [
            {
                "name": "list_customers",
                "description": "List all customers from Odoo",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "limit": {"type": "integer", "description": "Max results (default: 100)"}
                    }
                }
            },
            {
                "name": "get_open_invoices",
                "description": "Get all unpaid customer invoices",
                "inputSchema": {"type": "object", "properties": {}}
            },
            {
                "name": "get_overdue_invoices",
                "description": "Get all past-due invoices",
                "inputSchema": {"type": "object", "properties": {}}
            },
            {
                "name": "create_invoice",
                "description": "Create a customer invoice",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "partner_id": {"type": "integer", "description": "Customer ID"},
                        "lines": {
                            "type": "array",
                            "description": "Invoice lines",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "quantity": {"type": "number"},
                                    "price_unit": {"type": "number"}
                                }
                            }
                        },
                        "reference": {"type": "string", "description": "Invoice reference"},
                        "due_date": {"type": "string", "description": "Due date (YYYY-MM-DD)"}
                    },
                    "required": ["partner_id", "lines"]
                }
            },
            {
                "name": "create_payment",
                "description": "Record a payment received",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "partner_id": {"type": "integer", "description": "Customer ID"},
                        "amount": {"type": "number", "description": "Payment amount"},
                        "reference": {"type": "string", "description": "Payment reference"}
                    },
                    "required": ["partner_id", "amount"]
                }
            },
            {
                "name": "get_account_balances",
                "description": "Get account balances",
                "inputSchema": {"type": "object", "properties": {}}
            }
        ]
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": tools}
        }

    def _handle_tools_call(self, req_id: int, params: dict) -> dict:
        """Handle tools/call request."""
        tool_name = params.get("name")
        tool_args = params.get("arguments", {})

        if tool_name not in self.tools:
            return self._error_response(req_id, -32602, f"Unknown tool: {tool_name}")

        try:
            self._ensure_client()
            result = self.tools[tool_name](tool_args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(result, indent=2, default=str)}
                    ]
                }
            }
        except Exception as e:
            logger.error(f"Tool {tool_name} failed: {e}")
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {"type": "text", "text": f"Error: {str(e)}"}
                    ],
                    "isError": True
                }
            }

    def _error_response(self, req_id: int, code: int, message: str) -> dict:
        """Create an error response."""
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": code, "message": message}
        }

    # === Tool implementations ===

    def tool_list_customers(self, args: dict) -> list:
        """List customers."""
        limit = args.get("limit", 100)
        return self.client.list_customers(limit=limit)

    def tool_get_open_invoices(self, args: dict) -> list:
        """Get open invoices."""
        return self.client.get_open_invoices()

    def tool_get_overdue_invoices(self, args: dict) -> list:
        """Get overdue invoices."""
        return self.client.get_overdue_invoices()

    def tool_create_invoice(self, args: dict) -> dict:
        """Create an invoice."""
        partner_id = args["partner_id"]
        lines = args["lines"]
        reference = args.get("reference")
        due_date = args.get("due_date")

        invoice_id = self.client.create_invoice(
            partner_id=partner_id,
            lines=lines,
            reference=reference,
            due_date=due_date
        )

        # Post the invoice
        self.client.post_invoice(invoice_id)

        # Return the created invoice
        return self.client.get_invoice(invoice_id)

    def tool_create_payment(self, args: dict) -> dict:
        """Create a payment."""
        partner_id = args["partner_id"]
        amount = args["amount"]
        reference = args.get("reference")

        payment_id = self.client.create_payment(
            partner_id=partner_id,
            amount=amount,
            reference=reference
        )

        return {"payment_id": payment_id, "status": "posted"}

    def tool_get_account_balances(self, args: dict) -> list:
        """Get account balances."""
        return self.client.get_account_balances()


def main():
    """Main entry point - run MCP server over stdio."""
    server = MCPServer()

    # Read JSON-RPC requests from stdin, write responses to stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            request = json.loads(line)
            response = server.handle_request(request)
            print(json.dumps(response), flush=True)
        except json.JSONDecodeError as e:
            error_response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {e}"}
            }
            print(json.dumps(error_response), flush=True)


if __name__ == "__main__":
    main()
