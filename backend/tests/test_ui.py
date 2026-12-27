import httpx
import pytest

from app.main import app


@pytest.mark.asyncio
async def test_ui_assets_served_with_security_headers():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        html_res = await client.get("/ui/")
        assert html_res.status_code == 200
        assert "Twiggy Genie" in html_res.text
        assert "confirm-dialog" in html_res.text
        assert "default-src 'self'" in html_res.headers["content-security-policy"]
        assert html_res.headers["x-frame-options"] == "DENY"
        assert html_res.headers["x-content-type-options"] == "nosniff"

        css_res = await client.get("/ui/styles.css")
        assert css_res.status_code == 200

        js_res = await client.get("/ui/app.js")
        assert js_res.status_code == 200
        assert "innerHTML" not in js_res.text

        # Existing root, health, and protected MCP routes remain intact.
        root_res = await client.get("/")
        assert root_res.status_code == 200

        health_res = await client.get("/health")
        assert health_res.status_code == 200

        mcp_res = await client.get("/mcp")
        assert mcp_res.status_code == 401
