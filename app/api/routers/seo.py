from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse, Response

from app.core.config import settings

router = APIRouter(tags=["SEO"])


@router.get("/robots.txt", response_class=PlainTextResponse)
async def robots_txt() -> str:
    base = str(settings.site_base_url).rstrip("/")
    return "\n".join(
        [
            "User-agent: *",
            "Allow: /",
            "Disallow: /login",
            "Disallow: /app",
            "Disallow: /interviews",
            f"Sitemap: {base}/sitemap.xml",
        ]
    )


@router.get("/sitemap.xml")
async def sitemap_xml() -> Response:
    base = str(settings.site_base_url).rstrip("/")
    updated = datetime.now(UTC).date().isoformat()
    urls = [
        (f"{base}/", "weekly", "1.0"),
        (f"{base}/guide", "weekly", "0.8"),
    ]
    body = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for location, changefreq, priority in urls:
        body.extend(
            [
                "  <url>",
                f"    <loc>{location}</loc>",
                f"    <lastmod>{updated}</lastmod>",
                f"    <changefreq>{changefreq}</changefreq>",
                f"    <priority>{priority}</priority>",
                "  </url>",
            ]
        )
    body.append("</urlset>")
    return Response(content="\n".join(body), media_type="application/xml")
