# Smoke da imagem de produção, executado contra o container real no
# pr-quality-gate. O escopo é "o artefato sobe e fala HTTP/MCP"; regra de
# negócio fica no pytest.
#
# Variáveis: base_url (ex.: http://127.0.0.1:8080).


# ===== LIVENESS =====
GET {{base_url}}/health
HTTP 200
[Asserts]
header "Content-Type" contains "text/plain"
body == "OK"


# ===== READINESS =====
GET {{base_url}}/health/ready
HTTP 200
[Asserts]
jsonpath "$.status" == "ready"


# ===== MCP: initialize =====
POST {{base_url}}/mcp
Accept: application/json, text/event-stream
Content-Type: application/json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {"name": "hurl-smoke", "version": "1.0"}
  }
}
HTTP 200
[Asserts]
body contains "\"serverInfo\""
body contains "czrm-mcp-saude"


# ===== MCP: tools/call hello =====
# Funciona sem sessão porque o container roda com MCP_STATELESS_HTTP=true,
# como no cluster.
POST {{base_url}}/mcp
Accept: application/json, text/event-stream
Content-Type: application/json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {"name": "hello", "arguments": {"name": "smoke"}}
}
HTTP 200
[Asserts]
body contains "Olá, smoke!"
