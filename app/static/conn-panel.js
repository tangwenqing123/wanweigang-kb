/**
 * 统一关联面板 - 展示某个内容实体的所有关联
 * 改用事件委托，彻底避免 onclick 引号破坏问题
 */
function escHtml(str) {
  if (!str) return '';
  var div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

async function showConnections(contentType, contentId, containerSelector) {
  var container = document.querySelector(containerSelector);
  if (!container) return;

  container.innerHTML = '<span class="spinner"></span> 加载关联...';
  container.style.display = 'block';

  try {
    var r = await fetch('/api/links/' + contentType + '/' + contentId);
    var data = await r.json();
    var conn = data.connections;

    var html = '<div class="conn-panel">';
    var total = (conn.hot_topics ? conn.hot_topics.length : 0) +
                (conn.topic_analyses ? conn.topic_analyses.length : 0) +
                (conn.generated_articles ? conn.generated_articles.length : 0) +
                (conn.concepts ? conn.concepts.length : 0) +
                (conn.kb_articles ? conn.kb_articles.length : 0);

    html += '<div style="font-size:12px;color:var(--text-dim);margin-bottom:10px;">';
    html += '🔗 关联内容（' + total + '项）</div>';

    // 关联热点
    if (conn.hot_topics && conn.hot_topics.length) {
      html += '<div class="conn-section"><strong style="font-size:12px;color:#fdcb6e;">🔥 热点话题</strong>';
      for (var i = 0; i < conn.hot_topics.length; i++) {
        var h = conn.hot_topics[i];
        html += '<div class="conn-item conn-hot" data-id="' + h.id + '">';
        html += '<span>' + escHtml(String(h.title).substring(0, 40)) + '</span>';
        html += '<span class="conn-score">' + (h.hot_score || '') + '</span></div>';
      }
      html += '</div>';
    }

    // 选题角度
    if (conn.topic_analyses && conn.topic_analyses.length) {
      html += '<div class="conn-section"><strong style="font-size:12px;color:#00cec9;">📝 选题角度</strong>';
      for (var i = 0; i < conn.topic_analyses.length; i++) {
        var a = conn.topic_analyses[i];
        html += '<div class="conn-item conn-analysis" data-id="' + a.id + '">';
        html += '<span>' + escHtml(String(a.angle_title).substring(0, 40)) + '</span></div>';
      }
      html += '</div>';
    }

    // 已生成文章
    if (conn.generated_articles && conn.generated_articles.length) {
      html += '<div class="conn-section"><strong style="font-size:12px;color:#6c5ce7;">✍️ 已生成文章</strong>';
      for (var i = 0; i < conn.generated_articles.length; i++) {
        var a = conn.generated_articles[i];
        html += '<div class="conn-item conn-article" data-id="' + a.id + '">';
        html += '<span>' + escHtml(String(a.title).substring(0, 40)) + '</span></div>';
      }
      html += '</div>';
    }

    // 概念
    if (conn.concepts && conn.concepts.length) {
      html += '<div class="conn-section"><strong style="font-size:12px;color:#a29bfe;">🔗 概念</strong>';
      html += '<div style="display:flex;gap:4px;flex-wrap:wrap;margin-top:4px;">';
      for (var i = 0; i < conn.concepts.length; i++) {
        var c = conn.concepts[i];
        html += '<span class="conn-tag conn-concept" data-id="' + c.id + '">' + escHtml(c.name) + '</span>';
      }
      html += '</div></div>';
    }

    // 知识库文章
    if (conn.kb_articles && conn.kb_articles.length) {
      html += '<div class="conn-section"><strong style="font-size:12px;color:#00b894;">📄 万维钢原文</strong>';
      for (var i = 0; i < conn.kb_articles.length; i++) {
        var a = conn.kb_articles[i];
        html += '<div class="conn-item conn-kb" data-id="' + escHtml(a.id) + '">';
        html += '<span>' + escHtml(String(a.title).substring(0, 40)) + '</span></div>';
      }
      html += '</div>';
    }

    if (total === 0) {
      html += '<div style="font-size:12px;color:var(--text-dim);">暂无关联内容</div>';
    }

    html += '</div>';
    container.innerHTML = html;

    // 事件委托：点击事件由 container 统一处理
    container.onclick = function(e) {
      var target = e.target;
      // 找最近的 .conn-item 或 .conn-tag
      while (target && target !== container) {
        if (target.classList.contains('conn-hot')) {
          switchView('resonate');
          return;
        }
        if (target.classList.contains('conn-analysis') || target.classList.contains('conn-article')) {
          switchView('write');
          return;
        }
        if (target.classList.contains('conn-concept')) {
          switchView('graph');
          return;
        }
        if (target.classList.contains('conn-kb')) {
          var id = target.getAttribute('data-id') || '';
          fetch('/api/articles/' + encodeURIComponent(id))
            .then(function(r) { return r.json(); })
            .then(function(d) {
              if (d.data) {
                var tags = (d.data.tags || []).join(', ');
                alert('📄 ' + d.data.title + '\n来源: ' + (d.data.source || '未知') + '\n字数: ' + d.data.char_count);
              }
            });
          return;
        }
        target = target.parentElement;
      }
    };

  } catch(e) {
    container.innerHTML = '<div style="font-size:12px;color:var(--warn);">加载失败: ' + escHtml(e.message) + '</div>';
  }
}
