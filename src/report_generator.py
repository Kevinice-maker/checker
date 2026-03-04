"""
report_generator.py — 将 LLM 校验结果渲染为美观的 HTML 报告（浅色风格）
"""
from __future__ import annotations
import html
import json
from datetime import datetime
from pathlib import Path

_TYPE_STYLE: dict[str, tuple[str, str]] = {
    "错别字":       ("#dc2626", "✏️"),
    "术语错误":     ("#ea580c", "📖"),
    "参数不一致":   ("#d97706", "⚡"),
    "单位错误":     ("#7c3aed", "📐"),
    "信息缺失":     ("#64748b", "❓"),
    "广告违规":     ("#be123c", "🚫"),
    "关键参数缺失": ("#0369a1", "🔍"),
    "合理性存疑":   ("#b45309", "🤔"),
    "系统错误":     ("#374151", "⚠️"),
}

_AD_RULE_LABELS = {
    "A": "绝对化用语",
    "B": "虚假/夸大宣传",
    "C": "竞品贬低",
    "D": "无依据认证",
    "E": "促销价格不规范",
    "F": "隐私/安全夸大",
}


def _esc(s: object) -> str:
    return html.escape(str(s or ""))


def _type_badge(error_type: str) -> str:
    color, icon = _TYPE_STYLE.get(error_type, ("#64748b", "⚠️"))
    return (
        f'<span class="badge" style="background:{color}15;color:{color};'
        f'border:1px solid {color}40">{icon} {_esc(error_type)}</span>'
    )


def generate_html_report(
    result: dict,
    url: str = "",
    output_path: str | Path = "report.html",
) -> str:
    """生成 HTML 报告并写入文件，返回文件路径字符串。"""

    passed: bool = result.get("passed", False)
    category: str = result.get("category", "未知")
    errors: list[dict] = result.get("errors", [])
    suggestions: list[dict] = result.get("suggestions", [])
    reason: str = result.get("reason", "")
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    type_counts: dict[str, int] = {}
    for err in errors:
        t = err.get("type", "未知")
        type_counts[t] = type_counts.get(t, 0) + 1

    # ── 问题列表 ───────────────────────────────────────────────────
    error_cards = ""
    for i, err in enumerate(errors, 1):
        etype = err.get("type", "未知")
        color, _ = _TYPE_STYLE.get(etype, ("#64748b", ""))
        desc = _esc(err.get("description", ""))
        orig = _esc(err.get("original_text", ""))
        source = _esc(err.get("source", ""))
        img_url = err.get("image_url") or ""
        ad_rule = err.get("ad_rule") or ""

        ad_row = ""
        if ad_rule:
            label = _AD_RULE_LABELS.get(ad_rule, ad_rule)
            ad_row = f'''
            <div class="meta-row">
              <span class="meta-label">违规条款</span>
              <span class="ad-tag">{_esc(ad_rule)} · {_esc(label)}</span>
            </div>'''

        img_block = ""
        if img_url:
            img_block = f'''
            <div class="img-preview-wrap">
              <div class="meta-label" style="margin-bottom:6px">图片来源</div>
              <a href="{_esc(img_url)}" target="_blank">
                <img src="{_esc(img_url)}" class="img-preview"
                     alt="OCR图片预览" onerror="this.parentNode.parentNode.style.display='none'">
              </a>
              <div class="img-url-text">{_esc(img_url)}</div>
            </div>'''

        orig_row = ""
        if orig:
            orig_row = f'''
            <div class="meta-row">
              <span class="meta-label">原文内容</span>
              <code class="orig-text">{orig}</code>
            </div>'''

        error_cards += f"""
        <div class="error-card" style="border-left:4px solid {color}20;
             box-shadow: 0 1px 3px {color}15">
          <div class="error-header">
            <span class="error-num">#{i}</span>
            {_type_badge(etype)}
            <span class="source-tag">{source}</span>
          </div>
          <p class="error-desc">{desc}</p>
          {orig_row}{ad_row}{img_block}
        </div>"""

    # ── 建议列表 ───────────────────────────────────────────────────
    sugg_cards = ""
    for i, s in enumerate(suggestions, 1):
        aspect = _esc(s.get("aspect", "建议"))
        suggestion = _esc(s.get("suggestion", ""))
        sugg_cards += f"""
        <div class="sugg-card">
          <div class="sugg-header">
            <span class="sugg-num">💡 #{i}</span>
            <span class="sugg-aspect">{aspect}</span>
          </div>
          <p class="sugg-text">{suggestion}</p>
        </div>"""

    # ── 统计条形图 ────────────────────────────────────────────────
    stat_bars = ""
    for t, cnt in sorted(type_counts.items(), key=lambda x: -x[1]):
        color, icon = _TYPE_STYLE.get(t, ("#64748b", "⚠️"))
        pct = int(cnt / len(errors) * 100) if errors else 0
        stat_bars += f"""
          <div class="stat-item">
            <div class="stat-label">{icon} {_esc(t)}</div>
            <div class="stat-bar-wrap">
              <div class="stat-bar" style="width:{pct}%;background:{color}"></div>
            </div>
            <div class="stat-count" style="color:{color}">{cnt}</div>
          </div>"""

    pass_color = "#16a34a" if passed else "#dc2626"
    pass_bg    = "#f0fdf4" if passed else "#fef2f2"
    pass_text  = "✅ 通过" if passed else "❌ 不通过"

    url_section = ""
    if url:
        url_section = f"""
        <div class="url-bar">
          <span class="url-label">🔗 商品链接</span>
          <a href="{_esc(url)}" target="_blank" class="url-link">{_esc(url)}</a>
        </div>"""

    html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vmall 商详页巡检报告</title>
<style>
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, "PingFang SC", "Hiragino Sans GB",
                 "Microsoft YaHei", sans-serif;
    background: #f8fafc;
    color: #1e293b;
    min-height: 100vh;
    padding-bottom: 60px;
  }}

  /* ── Header ── */
  .header {{
    background: linear-gradient(135deg, #1e40af 0%, #3b82f6 60%, #0ea5e9 100%);
    padding: 36px 48px 28px;
    color: #fff;
  }}
  .header-top {{
    display: flex; align-items: center; gap: 14px; margin-bottom: 6px;
    flex-wrap: wrap;
  }}
  .logo {{
    font-size: 26px; font-weight: 800; letter-spacing: -0.3px; color: #fff;
  }}
  .badge-category {{
    background: #ffffff30; border: 1px solid #ffffff60;
    color: #fff; font-size: 12px; font-weight: 600;
    padding: 3px 12px; border-radius: 20px;
  }}
  .header-time {{ font-size: 13px; color: #bfdbfe; margin-top: 4px; }}

  /* ── URL bar ── */
  .url-bar {{
    background: #eff6ff;
    border-bottom: 1px solid #bfdbfe;
    padding: 12px 48px;
    display: flex; align-items: center; gap: 12px;
    flex-wrap: wrap;
  }}
  .url-label {{ font-size: 12px; font-weight: 700; color: #3b82f6; white-space: nowrap; }}
  .url-link {{
    font-size: 13px; color: #1d4ed8; text-decoration: none;
    word-break: break-all;
  }}
  .url-link:hover {{ text-decoration: underline; }}

  /* ── Result banner ── */
  .result-banner {{
    background: {pass_bg};
    border-bottom: 1px solid {pass_color}30;
    padding: 14px 48px;
    display: flex; align-items: center; gap: 16px;
  }}
  .result-text {{
    font-size: 20px; font-weight: 800; color: {pass_color};
  }}
  .result-counts {{ font-size: 13px; color: #64748b; }}

  /* ── Container ── */
  .container {{ max-width: 960px; margin: 0 auto; padding: 32px 24px; }}

  /* ── Section ── */
  .section {{ margin-bottom: 40px; }}
  .section-title {{
    font-size: 13px; font-weight: 700; color: #64748b;
    letter-spacing: 0.06em; text-transform: uppercase;
    border-bottom: 2px solid #e2e8f0;
    padding-bottom: 8px; margin-bottom: 20px;
  }}

  /* ── Summary ── */
  .summary-card {{
    background: #fff; border: 1px solid #e2e8f0;
    border-radius: 10px; padding: 18px 22px;
    line-height: 1.8; font-size: 14px; color: #334155;
    box-shadow: 0 1px 3px #0001;
  }}

  /* ── Stat grid ── */
  .stats-grid {{
    display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 14px; margin-bottom: 24px;
  }}
  .stat-box {{
    background: #fff; border: 1px solid #e2e8f0;
    border-radius: 10px; padding: 18px; text-align: center;
    box-shadow: 0 1px 3px #0001;
  }}
  .stat-box .num {{ font-size: 30px; font-weight: 800; }}
  .stat-box .lbl {{ font-size: 12px; color: #94a3b8; margin-top: 4px; }}

  .stat-panel {{
    background: #fff; border: 1px solid #e2e8f0;
    border-radius: 10px; padding: 18px 22px;
    box-shadow: 0 1px 3px #0001;
  }}
  .stat-panel-title {{
    font-size: 12px; font-weight: 700; color: #94a3b8;
    text-transform: uppercase; letter-spacing: .05em;
    margin-bottom: 14px;
  }}
  .stat-item {{
    display: flex; align-items: center; gap: 12px;
    padding: 8px 0; border-bottom: 1px solid #f1f5f9;
  }}
  .stat-item:last-child {{ border-bottom: none; }}
  .stat-label {{ width: 130px; font-size: 13px; flex-shrink: 0; color: #334155; }}
  .stat-bar-wrap {{
    flex: 1; background: #f1f5f9; border-radius: 4px; height: 7px;
  }}
  .stat-bar {{ height: 7px; border-radius: 4px; }}
  .stat-count {{ width: 24px; text-align: right; font-weight: 700; font-size: 14px; }}

  /* ── Error card ── */
  .error-card {{
    background: #fff; border: 1px solid #e2e8f0;
    border-radius: 10px; padding: 18px 20px; margin-bottom: 12px;
    border-left-width: 4px !important;
    transition: box-shadow .15s;
  }}
  .error-card:hover {{ box-shadow: 0 4px 12px #0001; }}
  .error-header {{
    display: flex; align-items: center; gap: 8px;
    margin-bottom: 10px; flex-wrap: wrap;
  }}
  .error-num {{
    font-size: 11px; font-weight: 700; color: #94a3b8;
    border: 1px solid #e2e8f0; border-radius: 4px; padding: 2px 6px;
  }}
  .badge {{
    font-size: 12px; font-weight: 600; padding: 3px 10px;
    border-radius: 20px; white-space: nowrap;
  }}
  .source-tag {{
    font-size: 11px; color: #94a3b8;
    background: #f8fafc; border: 1px solid #e2e8f0;
    padding: 2px 8px; border-radius: 4px;
  }}
  .error-desc {{
    font-size: 14px; line-height: 1.75; color: #334155; margin-bottom: 10px;
  }}
  .meta-row {{
    display: flex; align-items: flex-start; gap: 10px;
    font-size: 13px; margin-top: 8px;
  }}
  .meta-label {{
    font-size: 11px; font-weight: 700; color: #94a3b8;
    text-transform: uppercase; letter-spacing: .04em;
    padding-top: 2px; white-space: nowrap;
  }}
  .orig-text {{
    font-family: "SF Mono", "Fira Code", "Consolas", monospace;
    font-size: 12px; background: #fef9c3; border: 1px solid #fde68a;
    border-radius: 4px; padding: 2px 8px; color: #92400e;
    word-break: break-all;
  }}
  .ad-tag {{
    background: #fff1f2; border: 1px solid #fecdd3;
    color: #be123c; font-size: 12px; padding: 2px 8px; border-radius: 4px;
  }}

  /* ── Image preview ── */
  .img-preview-wrap {{
    margin-top: 12px; padding: 12px;
    background: #f8fafc; border: 1px solid #e2e8f0;
    border-radius: 8px;
  }}
  .img-preview {{
    display: block; max-width: 200px; max-height: 200px;
    border-radius: 6px; border: 1px solid #e2e8f0;
    margin-bottom: 6px; object-fit: contain;
  }}
  .img-url-text {{
    font-size: 11px; color: #94a3b8; word-break: break-all;
  }}

  /* ── Suggestion card ── */
  .sugg-card {{
    background: #fff; border: 1px solid #bfdbfe;
    border-left: 4px solid #3b82f6;
    border-radius: 10px; padding: 16px 20px; margin-bottom: 10px;
    box-shadow: 0 1px 3px #3b82f610;
  }}
  .sugg-header {{
    display: flex; align-items: center; gap: 10px; margin-bottom: 6px;
  }}
  .sugg-num {{ font-size: 12px; color: #3b82f6; font-weight: 700; }}
  .sugg-aspect {{ font-size: 14px; font-weight: 700; color: #1d4ed8; }}
  .sugg-text {{ font-size: 14px; line-height: 1.75; color: #475569; }}

  /* ── Empty ── */
  .empty {{
    text-align: center; padding: 40px; color: #94a3b8;
    font-size: 14px; background: #fff;
    border: 1px dashed #e2e8f0; border-radius: 10px;
  }}

  /* ── Footer ── */
  .footer {{
    text-align: center; margin-top: 60px;
    font-size: 12px; color: #94a3b8;
  }}
</style>
</head>
<body>

<!-- Header -->
<div class="header">
  <div class="header-top">
    <div class="logo">🔍 Vmall 商详页巡检报告</div>
    <span class="badge-category">📦 {_esc(category)}</span>
  </div>
  <div class="header-time">生成时间：{_esc(generated_at)}</div>
</div>

<!-- URL Bar -->
{url_section}

<!-- Result banner -->
<div class="result-banner">
  <div class="result-text">{pass_text}</div>
  <div class="result-counts">
    发现 <strong>{len(errors)}</strong> 个问题 &nbsp;·&nbsp;
    <strong>{len(suggestions)}</strong> 条优化建议 &nbsp;·&nbsp;
    品类：<strong>{_esc(category)}</strong>
  </div>
</div>

<div class="container">

  <!-- 概览统计 -->
  <div class="section">
    <div class="section-title">📊 检测概览</div>
    <div class="stats-grid">
      <div class="stat-box">
        <div class="num" style="color:{pass_color}">{'通过' if passed else '未通过'}</div>
        <div class="lbl">整体结果</div>
      </div>
      <div class="stat-box">
        <div class="num" style="color:#dc2626">{len(errors)}</div>
        <div class="lbl">发现问题</div>
      </div>
      <div class="stat-box">
        <div class="num" style="color:#2563eb">{len(suggestions)}</div>
        <div class="lbl">优化建议</div>
      </div>
      <div class="stat-box">
        <div class="num" style="color:#7c3aed">{len(type_counts)}</div>
        <div class="lbl">问题类型</div>
      </div>
    </div>
    {'<div class="stat-panel"><div class="stat-panel-title">问题类型分布</div>' + stat_bars + '</div>' if type_counts else ''}
  </div>

  <!-- 综合总结 -->
  <div class="section">
    <div class="section-title">📝 综合总结</div>
    <div class="summary-card">{_esc(reason)}</div>
  </div>

  <!-- 问题详情 -->
  <div class="section">
    <div class="section-title">⚠️ 问题详情（{len(errors)} 项）</div>
    {error_cards if errors else '<div class="empty">🎉 未发现任何问题</div>'}
  </div>

  <!-- 优化建议 -->
  <div class="section">
    <div class="section-title">💡 优化建议（{len(suggestions)} 条）</div>
    {sugg_cards if suggestions else '<div class="empty">暂无优化建议</div>'}
  </div>

  <div class="footer">由 Vmall Checker 自动生成 · {_esc(generated_at)}</div>
</div>

</body>
</html>"""

    output_path = Path(output_path)
    output_path.write_text(html_content, encoding="utf-8")
    return str(output_path)
