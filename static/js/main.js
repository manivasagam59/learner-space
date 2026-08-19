document.addEventListener('DOMContentLoaded', () => {
  initTopicsLoader();
  initSVGInteractivity();
  initDrawerEvents();
  initSearch();
  initCategoryFilters();
  initViewToggle();
  initBookmarks();
  initCodeCopy();
  initTableOfContents();
});

let allTopicsData = [];
let filteredTopicsData = [];
let currentPage = 1;
const ITEMS_PER_PAGE = 12;

let currentDrawerSlug = '';
let currentDrawerTitle = '';

/* --------------------------------------------------------------------------
   0. Interactive SVG Roadmap Node Click Navigation & Progress Tracker
   -------------------------------------------------------------------------- */
function getRoadmapProgress() {
  try {
    return JSON.parse(localStorage.getItem('sd_roadmap_progress') || '{}');
  } catch (e) {
    return {};
  }
}

function saveRoadmapProgress(progressObj) {
  try {
    localStorage.setItem('sd_roadmap_progress', JSON.stringify(progressObj));
  } catch (e) {}
}

function updateProgressHeaderStats() {
  const progressObj = getRoadmapProgress();
  const roadmapObj = document.getElementById('roadmapObject');
  if (!roadmapObj || !roadmapObj.contentDocument) return;

  const svgDoc = roadmapObj.contentDocument;
  let nodes = Array.from(svgDoc.querySelectorAll('g[data-type="topic"], g[data-type="subtopic"], g[data-type="title"], g.node'));
  if (!nodes || nodes.length === 0) {
    const gWithText = Array.from(svgDoc.querySelectorAll('g')).filter(g => g.querySelector('text') && g.textContent.trim().length > 0);
    nodes = gWithText.length > 0 ? gWithText : Array.from(svgDoc.querySelectorAll('text'));
  }

  const nodeTitles = new Set();
  nodes.forEach(node => {
    let rawTitle = node.getAttribute('data-title') || '';
    if (!rawTitle) {
      const textEl = node.querySelector('text') || node;
      rawTitle = (textEl.textContent || '').trim();
    }
    rawTitle = rawTitle.replace(/\s+/g, ' ').trim();
    if (rawTitle && rawTitle.length > 1 && rawTitle.length < 80 && !rawTitle.includes('<')) {
      const slug = rawTitle.toLowerCase().replace(/[^a-z0-9\s-]/g, '').trim().replace(/\s+/g, '-');
      nodeTitles.add(slug);
    }
  });

  const total = nodeTitles.size || 15;
  let learnedCount = 0;
  let inProgressCount = 0;

  nodeTitles.forEach(slug => {
    const st = progressObj[slug];
    if (st === 'learned') learnedCount++;
    else if (st === 'in-progress') inProgressCount++;
  });

  const remainingCount = Math.max(0, total - learnedCount - inProgressCount);
  const percent = Math.round((learnedCount / total) * 100);

  const percentEl = document.getElementById('roadmapProgressPercent');
  const barEl = document.getElementById('roadmapProgressBar');
  const learnedEl = document.getElementById('roadmapLearnedCount');
  const inProgressEl = document.getElementById('roadmapInProgressCount');
  const remainingEl = document.getElementById('roadmapRemainingCount');

  if (percentEl) percentEl.textContent = `${percent}% Completed`;
  if (barEl) barEl.style.width = `${percent}%`;
  if (learnedEl) learnedEl.textContent = learnedCount;
  if (inProgressEl) inProgressEl.textContent = inProgressCount;
  if (remainingEl) remainingEl.textContent = remainingCount;

  applySVGProgressNodeStyles(svgDoc, progressObj);
}

function applySVGProgressNodeStyles(svgDoc, progressObj) {
  if (!svgDoc) return;
  let styleEl = svgDoc.querySelector('style#progressNodeStyle');
  if (!styleEl) {
    styleEl = svgDoc.createElementNS('http://www.w3.org/2000/svg', 'style');
    styleEl.id = 'progressNodeStyle';
    styleEl.textContent = `
      .node-status-learned rect {
        stroke: #4ade80 !important;
        stroke-width: 3.5px !important;
        filter: drop-shadow(0 0 8px rgba(74, 222, 128, 0.7)) !important;
      }
      .node-status-learned text {
        fill: #4ade80 !important;
        font-weight: bold !important;
      }
      .node-status-in-progress rect {
        stroke: #fbbf24 !important;
        stroke-width: 3px !important;
        filter: drop-shadow(0 0 6px rgba(251, 191, 36, 0.6)) !important;
      }
      .node-status-in-progress text {
        fill: #fbbf24 !important;
        font-weight: bold !important;
      }
    `;
    svgDoc.querySelector('svg')?.appendChild(styleEl);
  }

  let nodes = Array.from(svgDoc.querySelectorAll('g[data-type="topic"], g[data-type="subtopic"], g[data-type="title"], g.node'));
  if (!nodes || nodes.length === 0) {
    const gWithText = Array.from(svgDoc.querySelectorAll('g')).filter(g => g.querySelector('text') && g.textContent.trim().length > 0);
    nodes = gWithText.length > 0 ? gWithText : Array.from(svgDoc.querySelectorAll('text'));
  }

  nodes.forEach(node => {
    let rawTitle = node.getAttribute('data-title') || '';
    if (!rawTitle) {
      const textEl = node.querySelector('text') || node;
      rawTitle = (textEl.textContent || '').trim();
    }
    rawTitle = rawTitle.replace(/\s+/g, ' ').trim();
    const slug = rawTitle.toLowerCase().replace(/[^a-z0-9\s-]/g, '').trim().replace(/\s+/g, '-');

    node.classList.remove('node-status-learned', 'node-status-in-progress');
    const st = progressObj[slug];
    if (st === 'learned') {
      node.classList.add('node-status-learned');
    } else if (st === 'in-progress') {
      node.classList.add('node-status-in-progress');
    }
  });
}

function setNodeProgressStatus(newStatus) {
  if (!currentDrawerSlug) return;
  const progressObj = getRoadmapProgress();
  progressObj[currentDrawerSlug] = newStatus;
  saveRoadmapProgress(progressObj);

  updateDrawerStatusUI(newStatus);
  updateProgressHeaderStats();
}

function updateDrawerStatusUI(status) {
  const badgeEl = document.getElementById('drawerStatusBadge');
  const buttons = document.querySelectorAll('.drawer-status-btn');

  const statusConfig = {
    'learned': { text: 'Learned', color: '#4ade80', bg: 'rgba(74, 222, 128, 0.2)', border: 'rgba(74, 222, 128, 0.5)', shadow: '0 0 10px rgba(74, 222, 128, 0.35)' },
    'in-progress': { text: 'In Progress', color: '#fbbf24', bg: 'rgba(251, 191, 36, 0.2)', border: 'rgba(251, 191, 36, 0.5)', shadow: '0 0 10px rgba(251, 191, 36, 0.35)' },
    'to-learn': { text: 'To Learn', color: '#94a3b8', bg: 'rgba(255, 255, 255, 0.1)', border: 'var(--border-medium)', shadow: 'none' }
  };

  const cfg = statusConfig[status] || statusConfig['to-learn'];
  if (badgeEl) {
    badgeEl.textContent = cfg.text;
    badgeEl.style.color = cfg.color;
    badgeEl.style.background = cfg.bg;
    badgeEl.style.border = `1px solid ${cfg.border}`;
  }

  buttons.forEach(btn => {
    const btnStatus = btn.getAttribute('data-status');
    if (btnStatus === status) {
      btn.style.color = cfg.color;
      btn.style.background = cfg.bg;
      btn.style.boxShadow = cfg.shadow;
    } else {
      btn.style.color = '#64748b';
      btn.style.background = 'transparent';
      btn.style.boxShadow = 'none';
    }
  });
}

function initSVGInteractivity() {
  const roadmapObj = document.getElementById('roadmapObject');
  if (!roadmapObj) return;

  const handleSVGDoc = (svgDoc) => {
    if (!svgDoc) return;

    let styleEl = svgDoc.querySelector('style#interactiveStyle');
    if (!styleEl) {
      styleEl = svgDoc.createElementNS('http://www.w3.org/2000/svg', 'style');
      styleEl.id = 'interactiveStyle';
      styleEl.textContent = `
        g[data-type="topic"], g[data-type="subtopic"], g[data-type="title"], g.node, .interactive-node {
          cursor: pointer !important;
          transition: transform 0.2s ease, filter 0.2s ease;
        }
        g[data-type="topic"]:hover rect, g[data-type="subtopic"]:hover rect, g.node:hover rect {
          stroke: #38bdf8 !important;
          stroke-width: 3px !important;
          filter: drop-shadow(0 0 10px rgba(56, 189, 248, 0.6));
        }
        g[data-type="topic"]:hover text, g[data-type="subtopic"]:hover text, g.node:hover text {
          font-weight: bold !important;
          fill: #38bdf8 !important;
        }
      `;
      svgDoc.querySelector('svg')?.appendChild(styleEl);
    }

    let nodes = Array.from(svgDoc.querySelectorAll('g[data-type="topic"], g[data-type="subtopic"], g[data-type="title"], g.node'));
    if (!nodes || nodes.length === 0) {
      const gWithText = Array.from(svgDoc.querySelectorAll('g')).filter(g => g.querySelector('text') && g.textContent.trim().length > 0);
      nodes = gWithText.length > 0 ? gWithText : Array.from(svgDoc.querySelectorAll('text'));
    }

    nodes.forEach(node => {
      node.style.cursor = 'pointer';
      node.classList.add('interactive-node');

      node.addEventListener('mouseenter', () => {
        let rawTitle = node.getAttribute('data-title') || '';
        if (!rawTitle) {
          const textEl = node.querySelector('text') || node;
          rawTitle = (textEl.textContent || '').trim();
        }
        rawTitle = rawTitle.replace(/\s+/g, ' ').trim();
        if (!rawTitle || rawTitle.length > 80) return;
        const slug = rawTitle.toLowerCase().replace(/[^a-z0-9\s-]/g, '').trim().replace(/\s+/g, '-');
        showHoverPopover(node, slug, roadmapObj);
      });

      node.addEventListener('mouseleave', () => {
        popoverHideTimer = setTimeout(() => {
          hideHoverPopover();
        }, 300);
      });

      node.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();

        let rawTitle = node.getAttribute('data-title') || '';
        if (!rawTitle) {
          const textEl = node.querySelector('text') || node;
          rawTitle = (textEl.textContent || '').trim();
        }
        rawTitle = rawTitle.replace(/\s+/g, ' ').trim();
        if (!rawTitle || rawTitle.length > 100) return;

        const slug = rawTitle.toLowerCase().replace(/[^a-z0-9\s-]/g, '').trim().replace(/\s+/g, '-');
        openTopicDrawer(slug, rawTitle);
      });
    });

    // Initial update of progress bar and SVG node badges
    updateProgressHeaderStats();
  };

  roadmapObj.addEventListener('load', () => {
    try {
      const svgDoc = roadmapObj.contentDocument;
      handleSVGDoc(svgDoc);
    } catch (err) {
      console.warn('Could not attach SVG object click listener:', err);
    }
  });

  // Fetch roadmap mappings for Custom URL drawer resolution
  fetch('/api/roadmap-mappings')
    .then(res => res.json())
    .then(data => {
      window.allRoadmapMappingsData = data;
    })
    .catch(() => {});

  if (roadmapObj.contentDocument && roadmapObj.contentDocument.querySelector('svg')) {
    handleSVGDoc(roadmapObj.contentDocument);
  }
}

/* --------------------------------------------------------------------------
   0.01 Floating Node Progress Quick Status Popover Engine
   -------------------------------------------------------------------------- */
let popoverHideTimer = null;
let currentHoveredNodeSlug = '';
let isPopoverActive = false;

function setupSVGNodeHoverPopover() {
  let popover = document.getElementById('svgNodeHoverPopover');
  if (!popover) {
    popover = document.createElement('div');
    popover.id = 'svgNodeHoverPopover';
    popover.style.cssText = `
      position: fixed;
      z-index: 99999;
      display: none;
      background: #0f172a;
      border: 1px solid rgba(56, 189, 248, 0.4);
      border-radius: 8px;
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.85), 0 0 15px rgba(56, 189, 248, 0.25);
      padding: 3px;
      font-family: 'Inter', system-ui, sans-serif;
      transition: opacity 0.15s ease, transform 0.15s ease;
      opacity: 0;
      transform: translateY(4px);
    `;
    popover.innerHTML = `
      <div style="display: flex; align-items: center; gap: 2px;">
        <button type="button" class="node-hover-popover-btn" data-status="in-progress" title="Mark as Learning" style="padding: 4px 9px; font-size: 0.75rem; font-weight: 600; border-radius: 6px; border: none; background: transparent; color: #cbd5e1; cursor: pointer; display: inline-flex; align-items: center; gap: 4px; transition: all 0.15s ease;">
          <i class='bx bx-book-open' style="color: #c084fc; font-size: 0.95rem;"></i> Learning
        </button>

        <div style="width: 1px; height: 14px; background: rgba(255,255,255,0.12);"></div>

        <button type="button" class="node-hover-popover-btn" data-status="learned" title="Mark as Done" style="padding: 4px 9px; font-size: 0.75rem; font-weight: 600; border-radius: 6px; border: none; background: transparent; color: #cbd5e1; cursor: pointer; display: inline-flex; align-items: center; gap: 4px; transition: all 0.15s ease;">
          <i class='bx bx-check' style="color: #4ade80; font-size: 1rem;"></i> Done
        </button>

        <div style="width: 1px; height: 14px; background: rgba(255,255,255,0.12);"></div>

        <button type="button" class="node-hover-popover-btn" data-status="to-learn" title="Reset status" style="padding: 4px 9px; font-size: 0.75rem; font-weight: 600; border-radius: 6px; border: none; background: transparent; color: #cbd5e1; cursor: pointer; display: inline-flex; align-items: center; gap: 4px; transition: all 0.15s ease;">
          <i class='bx bx-x' style="color: #f87171; font-size: 0.95rem;"></i> Skip
        </button>
      </div>
    `;
    document.body.appendChild(popover);

    popover.querySelectorAll('.node-hover-popover-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        const targetStatus = btn.getAttribute('data-status');
        if (currentHoveredNodeSlug && targetStatus) {
          const progressObj = getRoadmapProgress();
          if (targetStatus === 'to-learn') {
            delete progressObj[currentHoveredNodeSlug];
          } else {
            progressObj[currentHoveredNodeSlug] = targetStatus;
          }
          saveRoadmapProgress(progressObj);
          updateProgressHeaderStats();
          updateHoverPopoverActiveState(targetStatus);
        }
      });

      btn.addEventListener('mouseenter', () => {
        isPopoverActive = true;
        if (popoverHideTimer) clearTimeout(popoverHideTimer);
        btn.style.background = 'rgba(255,255,255,0.12)';
      });
      btn.addEventListener('mouseleave', () => {
        updateHoverPopoverActiveState(getRoadmapProgress()[currentHoveredNodeSlug] || 'to-learn');
      });
    });

    popover.addEventListener('mouseenter', () => {
      isPopoverActive = true;
      if (popoverHideTimer) clearTimeout(popoverHideTimer);
    });
    popover.addEventListener('mouseleave', () => {
      isPopoverActive = false;
      popoverHideTimer = setTimeout(() => {
        hideHoverPopover();
      }, 300);
    });
  }
}

function updateHoverPopoverActiveState(currentStatus) {
  const popover = document.getElementById('svgNodeHoverPopover');
  if (!popover) return;
  popover.querySelectorAll('.node-hover-popover-btn').forEach(btn => {
    const st = btn.getAttribute('data-status');
    if (st === currentStatus) {
      if (st === 'learned') {
        btn.style.background = 'rgba(74, 222, 128, 0.22)';
        btn.style.color = '#4ade80';
      } else if (st === 'in-progress') {
        btn.style.background = 'rgba(192, 132, 252, 0.22)';
        btn.style.color = '#c084fc';
      } else {
        btn.style.background = 'rgba(255, 255, 255, 0.18)';
        btn.style.color = '#fff';
      }
    } else {
      btn.style.background = 'transparent';
      btn.style.color = '#cbd5e1';
    }
  });
}

function showHoverPopover(node, slug, roadmapObj) {
  if (isPopoverActive) return;

  setupSVGNodeHoverPopover();
  currentHoveredNodeSlug = slug;
  if (popoverHideTimer) clearTimeout(popoverHideTimer);

  const popover = document.getElementById('svgNodeHoverPopover');
  if (!popover) return;

  const nodeRect = node.getBoundingClientRect();
  const objRect = roadmapObj.getBoundingClientRect();

  const popoverWidth = 230;
  const popoverHeight = 34;

  // Position flush against node top to prevent cursor crossing into upper node
  const top = objRect.top + nodeRect.top - popoverHeight + 2;
  const left = objRect.left + nodeRect.left + (nodeRect.width / 2) - (popoverWidth / 2);

  popover.style.top = `${Math.max(5, top)}px`;
  popover.style.left = `${Math.max(5, left)}px`;
  popover.style.display = 'block';

  const progressObj = getRoadmapProgress();
  updateHoverPopoverActiveState(progressObj[slug] || 'to-learn');

  setTimeout(() => {
    popover.style.opacity = '1';
    popover.style.transform = 'translateY(0)';
  }, 10);
}

function hideHoverPopover() {
  if (isPopoverActive) return;
  const popover = document.getElementById('svgNodeHoverPopover');
  if (!popover) return;
  popover.style.opacity = '0';
  popover.style.transform = 'translateY(4px)';
  setTimeout(() => {
    if (popover.style.opacity === '0') {
      popover.style.display = 'none';
    }
  }, 150);
}

/* --------------------------------------------------------------------------
   0.1 Topic Preview Drawer Component & Modal Engine
   -------------------------------------------------------------------------- */
function openTopicDrawer(topicSlug, titleFallback) {
  currentDrawerSlug = topicSlug;
  currentDrawerTitle = titleFallback;

  const progressObj = getRoadmapProgress();
  const currentStatus = progressObj[topicSlug] || 'to-learn';
  updateDrawerStatusUI(currentStatus);
  const drawer = document.getElementById('topicDrawer');
  const overlay = document.getElementById('topicDrawerOverlay');
  if (!drawer || !overlay) {
    window.location.href = `/topic/${topicSlug}`;
    return;
  }

  // Combine dataset sources
  const dataset = (allTopicsData && allTopicsData.length > 0) ? allTopicsData : (window.topicPostsData || []);
  const cleanTitle = (titleFallback || '').toLowerCase().trim();
  const cleanSlug = (topicSlug || '').toLowerCase().trim();

  const titleEl = document.getElementById('drawerTitle');
  const categoryEl = document.getElementById('drawerCategory');
  const readTimeEl = document.getElementById('drawerReadTime');
  const statsEl = document.getElementById('drawerStats');
  const descEl = document.getElementById('drawerDesc');
  const tagsEl = document.getElementById('drawerTags');
  const contentEl = document.getElementById('drawerContent');
  const fullPageBtn = document.getElementById('drawerFullPageBtn') || document.getElementById('drawerFullBtn');

  // 0. Check for Custom URL mapping from roadmap_mappings
  const customUrlMapping = (window.allRoadmapMappingsData || []).find(m => 
    m.node_title && (
      m.node_title.toLowerCase().trim() === cleanSlug ||
      (cleanTitle && m.node_title.toLowerCase().trim() === cleanTitle)
    ) && m.custom_url
  );

  if (customUrlMapping && customUrlMapping.custom_url) {
    const customUrl = customUrlMapping.custom_url;
    if (titleEl) titleEl.textContent = titleFallback || topicSlug;
    if (categoryEl) categoryEl.textContent = 'Custom Resource Link';
    if (readTimeEl) readTimeEl.style.display = 'none';
    if (statsEl) statsEl.style.display = 'none';
    if (descEl) {
      descEl.style.display = 'block';
      descEl.textContent = `Embedded preview of custom linked resource: ${customUrl}`;
    }
    if (tagsEl) tagsEl.innerHTML = '';

    if (contentEl) {
      contentEl.innerHTML = `
        <div style="margin-top: 0.75rem; display: flex; flex-direction: column; gap: 0.85rem;">
          <div style="display: flex; align-items: center; justify-content: space-between; background: #14151b; padding: 0.65rem 0.9rem; border-radius: 8px; border: 1px solid var(--border-medium); gap: 0.5rem;">
            <span style="font-size: 0.8rem; color: #c084fc; font-family: 'JetBrains Mono', monospace; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
              <i class='bx bx-globe'></i> ${customUrl}
            </span>
            <a href="${customUrl}" target="_blank" rel="noopener noreferrer" style="padding: 0.35rem 0.85rem; font-size: 0.78rem; font-weight: 700; border-radius: 6px; background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%); border: 1px solid #38bdf8; color: #fff; text-decoration: none; display: inline-flex; align-items: center; gap: 0.3rem; flex-shrink: 0; box-shadow: 0 2px 8px rgba(56,189,248,0.25);">
              Open in New Tab <i class='bx bx-link-external'></i>
            </a>
          </div>

          <div style="width: 100%; height: 480px; border-radius: 8px; overflow: hidden; border: 1px solid var(--border-medium); background: #000; position: relative;">
            <iframe src="${customUrl}" style="width: 100%; height: 100%; border: none; display: block;" title="Embedded Resource Preview"></iframe>
          </div>
        </div>
      `;
    }
    if (fullPageBtn) {
      fullPageBtn.setAttribute('href', customUrl);
      fullPageBtn.setAttribute('target', '_blank');
      fullPageBtn.innerHTML = `Open Custom Link <i class='bx bx-link-external'></i>`;
    }
    drawer.classList.add('open');
    overlay.classList.add('open');
    return;
  }
  
  // Look up post with EXPLICIT roadmap_block matching this SVG block title or slug
  let topic = dataset.find(t => t.roadmap_block && (
    t.roadmap_block.toLowerCase().trim() === cleanSlug ||
    (cleanTitle && t.roadmap_block.toLowerCase().trim() === cleanTitle)
  ));

  if (topic) {
    if (titleEl) titleEl.textContent = topic.title;
    if (categoryEl) categoryEl.textContent = topic.category || '';
    if (readTimeEl) {
      if (topic.read_time) {
        readTimeEl.style.display = 'inline';
        readTimeEl.textContent = topic.read_time;
      } else {
        readTimeEl.style.display = 'none';
      }
    }
    if (statsEl) {
      if (topic.stats) {
        statsEl.style.display = 'inline';
        statsEl.textContent = topic.stats;
      } else {
        statsEl.style.display = 'none';
      }
    }
    if (descEl) {
      if (topic.description && topic.description.trim()) {
        descEl.style.display = 'block';
        descEl.textContent = topic.description;
      } else {
        descEl.style.display = 'none';
        descEl.textContent = '';
      }
    }

    if (tagsEl) {
      tagsEl.style.display = 'none';
      tagsEl.innerHTML = '';
    }
    
    if (contentEl) {
      if (topic.content) {
        contentEl.innerHTML = topic.content;
      } else {
        contentEl.innerHTML = `
          <div class="callout-box" style="padding: 1.25rem; background: rgba(56, 189, 248, 0.08); border: 1px solid rgba(56, 189, 248, 0.25); border-radius: 8px; margin-top: 1rem;">
            <div style="display: flex; align-items: flex-start; gap: 0.75rem;">
              <i class='bx bx-info-circle' style="font-size: 1.4rem; color: #38bdf8; margin-top: 0.1rem;"></i>
              <div>
                <div style="font-weight: 700; color: #fff; margin-bottom: 0.35rem;">Guide Overview</div>
                <div style="font-size: 0.9rem; color: #cbd5e1; line-height: 1.5;">${topic.description || `Detailed architecture guide and implementation benchmarks for <strong>${topic.title}</strong>.`}</div>
              </div>
            </div>
          </div>
        `;
      }
    }

    if (fullPageBtn) fullPageBtn.setAttribute('href', `/topic/${topic.slug}`);
  } else {
    if (titleEl) titleEl.textContent = titleFallback || topicSlug;
    if (categoryEl) categoryEl.textContent = '';
    if (readTimeEl) readTimeEl.style.display = 'none';
    if (statsEl) statsEl.style.display = 'none';
    if (descEl) {
      descEl.style.display = 'none';
      descEl.textContent = '';
    }
    if (tagsEl) tagsEl.innerHTML = '';
    if (contentEl) {
      contentEl.innerHTML = `
        <div class="callout-box" style="padding: 1.25rem; background: rgba(56, 189, 248, 0.08); border: 1px solid rgba(56, 189, 248, 0.25); border-radius: 8px; margin-top: 1rem;">
          <div style="display: flex; align-items: flex-start; gap: 0.75rem;">
            <i class='bx bx-info-circle' style="font-size: 1.4rem; color: #38bdf8; margin-top: 0.1rem;"></i>
            <div>
              <div style="font-weight: 700; color: #fff; margin-bottom: 0.35rem;">Roadmap Block</div>
              <div style="font-size: 0.9rem; color: #cbd5e1; line-height: 1.5;">Explore architecture details or map custom articles to <strong>${titleFallback || topicSlug}</strong>.</div>
            </div>
          </div>
        </div>
      `;
    }
    if (fullPageBtn) fullPageBtn.setAttribute('href', `/topic/${topicSlug}`);
  }

  drawer.classList.add('open');
  overlay.classList.add('open');
}

function initDrawerEvents() {
  const drawer = document.getElementById('topicDrawer');
  const overlay = document.getElementById('topicDrawerOverlay');
  const closeBtn = document.getElementById('closeDrawerBtn');

  if (!drawer || !overlay) return;

  const closeDrawer = () => {
    drawer.classList.remove('open');
    overlay.classList.remove('open');
  };

  if (closeBtn) closeBtn.addEventListener('click', closeDrawer);
  if (overlay) overlay.addEventListener('click', closeDrawer);

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && drawer.classList.contains('open')) {
      closeDrawer();
    }
  });
}

/* --------------------------------------------------------------------------
   0. JSON API Data Loader & Card Renderer with Pagination
   -------------------------------------------------------------------------- */
async function initTopicsLoader() {
  try {
    const topicsGrid = document.getElementById('topicsGrid');
    // Only run JS-driven card rendering on pages that opt in via data-api="true"
    // The root index page uses Jinja-rendered topic (roadmap) cards — skip it.
    if (!topicsGrid || topicsGrid.getAttribute('data-api') !== 'true') return;

    const response = await fetch('/api/topics');
    if (!response.ok) throw new Error(`HTTP status: ${response.status}`);
    allTopicsData = await response.json();
    filteredTopicsData = [...allTopicsData];
    currentPage = 1;
    renderPaginatedTopics();
  } catch (error) {
    console.warn('Unable to load /api/topics via fetch:', error);
    initBookmarks();
  }
}

function renderPaginatedTopics() {
  const totalItems = filteredTopicsData.length;
  const totalPages = Math.ceil(totalItems / ITEMS_PER_PAGE) || 1;

  if (currentPage > totalPages) currentPage = totalPages;
  if (currentPage < 1) currentPage = 1;

  const startIndex = (currentPage - 1) * ITEMS_PER_PAGE;
  const endIndex = Math.min(startIndex + ITEMS_PER_PAGE, totalItems);
  const currentTopics = filteredTopicsData.slice(startIndex, endIndex);

  renderTopicCards(currentTopics);
  initBookmarks();
  renderPaginationControls(totalItems, totalPages, startIndex, endIndex);

  // Toggle Empty State message & Pagination Visibility
  const noResultsEl = document.getElementById('noResults');
  const paginationWrapper = document.getElementById('paginationWrapper');
  if (noResultsEl) {
    noResultsEl.style.display = totalItems === 0 ? 'block' : 'none';
  }
  if (paginationWrapper) {
    paginationWrapper.style.display = totalItems > 0 ? 'flex' : 'none';
  }
}

function renderPaginationControls(totalItems, totalPages, startIndex, endIndex) {
  const pageRangeEl = document.getElementById('pageRange');
  const totalItemsCountEl = document.getElementById('totalItemsCount');
  const paginationButtonsEl = document.getElementById('paginationButtons');

  if (pageRangeEl && totalItemsCountEl) {
    if (totalItems === 0) {
      pageRangeEl.textContent = '0';
    } else {
      pageRangeEl.textContent = `${startIndex + 1}–${endIndex}`;
    }
    totalItemsCountEl.textContent = totalItems;
  }

  if (!paginationButtonsEl) return;

  if (totalPages <= 1) {
    paginationButtonsEl.innerHTML = '';
    return;
  }

  let buttonsHtml = `
    <button class="page-btn" ${currentPage === 1 ? 'disabled' : ''} onclick="changePage(${currentPage - 1})" title="Previous Page">
      <i class='bx bx-chevron-left'></i>
    </button>
  `;

  for (let i = 1; i <= totalPages; i++) {
    buttonsHtml += `
      <button class="page-btn ${i === currentPage ? 'active' : ''}" onclick="changePage(${i})">
        ${i}
      </button>
    `;
  }

  buttonsHtml += `
    <button class="page-btn" ${currentPage === totalPages ? 'disabled' : ''} onclick="changePage(${currentPage + 1})" title="Next Page">
      <i class='bx bx-chevron-right'></i>
    </button>
  `;

  paginationButtonsEl.innerHTML = buttonsHtml;
}

window.changePage = function(pageNumber) {
  currentPage = pageNumber;
  renderPaginatedTopics();

  // Smooth scroll to top of filter bar
  const filterBar = document.querySelector('.filter-bar');
  if (filterBar) {
    filterBar.scrollIntoView({ behavior: 'smooth' });
  }
};

function renderTopicCards(topics) {
  const topicsGrid = document.getElementById('topicsGrid');
  if (!topicsGrid) return;

  const savedBookmarks = JSON.parse(localStorage.getItem('sd_saved_topics') || '[]');

  topicsGrid.innerHTML = topics.map(topic => {
    const tagsHtml = (topic.tags || []).map(tag => `<span class="tag">${tag}</span>`).join('');
    const isSaved = savedBookmarks.includes(topic.slug);
    const bookmarkIcon = isSaved ? "bx bxs-bookmark" : "bx bx-bookmark";

    return `
      <article class="topic-card" data-category="${topic.category}" data-id="${topic.slug}">
        <div>
          <div class="card-header">
            <div class="card-icon">
              <i class='bx ${topic.icon}'></i>
            </div>
            <div class="card-actions">
              <span class="card-cat-badge">${topic.category}</span>
              <button class="bookmark-btn ${isSaved ? 'saved' : ''}" data-id="${topic.slug}" title="Save topic">
                <i class='${bookmarkIcon}'></i>
              </button>
            </div>
          </div>
          <h3 class="topic-title">${topic.title}</h3>
          <p class="topic-desc">${topic.description}</p>
          <div class="topic-tags">
            ${tagsHtml}
          </div>
        </div>
        <div class="card-footer">
          <div class="meta-item">
            <i class='bx bx-time'></i> ${topic.read_time}
          </div>
          <a href="/topic/${topic.slug}" class="card-link">
            Explore Topic <i class='bx bx-right-arrow-alt'></i>
          </a>
        </div>
      </article>
    `;
  }).join('');
}

/* --------------------------------------------------------------------------
   1. Live Fuzzy Global Search with Real-Time Auto-Suggestions & Keyboard Nav
   -------------------------------------------------------------------------- */
function initSearch() {
  const searchInput = document.getElementById('searchInput');
  if (!searchInput) return;

  const searchBox = searchInput.closest('.search-box');
  if (!searchBox) return;

  // Keyboard shortcut listeners (Ctrl+K or /)
  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
      e.preventDefault();
      searchInput.focus();
    } else if (e.key === '/' && document.activeElement !== searchInput) {
      e.preventDefault();
      searchInput.focus();
    }
  });

  // Create autocomplete menu overlay container
  let menu = document.getElementById('searchAutocompleteMenu');
  if (!menu) {
    menu = document.createElement('div');
    menu.id = 'searchAutocompleteMenu';
    menu.className = 'search-autocomplete-menu';
    menu.style.display = 'none';
    menu.innerHTML = `
      <div class="search-autocomplete-header">
        <span>Suggested Matches</span>
        <span id="searchResultCount">0 matches</span>
      </div>
      <div class="search-autocomplete-list" id="searchAutocompleteList"></div>
      <div class="search-autocomplete-footer">
        <span><kbd>↑</kbd> <kbd>↓</kbd> navigate</span>
        <span><kbd>↵</kbd> select</span>
        <span><kbd>esc</kbd> dismiss</span>
      </div>
    `;
    searchBox.appendChild(menu);
  }

  const listEl = document.getElementById('searchAutocompleteList');
  const countEl = document.getElementById('searchResultCount');
  let selectedIndex = -1;
  let searchData = [];

  // Fetch topics dataset
  fetch('/api/topics')
    .then(res => res.json())
    .then(data => {
      searchData = data || [];
    })
    .catch(() => { searchData = []; });

  function highlightMatch(text, query) {
    if (!query || !text) return text || '';
    const cleanQ = query.replace(/[^a-zA-Z0-9\s]/g, '').trim();
    if (!cleanQ) return text;
    const regex = new RegExp(`(${cleanQ})`, 'gi');
    return String(text).replace(regex, '<mark class="search-highlight">$1</mark>');
  }

  function renderSuggestions(query) {
    const cleanQ = query.trim().toLowerCase();
    if (!cleanQ) {
      menu.style.display = 'none';
      return;
    }

    const datasetToUse = (searchData && searchData.length > 0) ? searchData : (allTopicsData || []);

    const matches = datasetToUse.map(item => {
      let score = 0;
      const titleLower = (item.title || '').toLowerCase();
      const catLower = (item.category || '').toLowerCase();
      const blockLower = (item.roadmap_block || '').toLowerCase();
      const descLower = (item.description || '').toLowerCase();
      const tagsArr = Array.isArray(item.tags) ? item.tags : (item.tags ? item.tags.split(',') : []);

      if (titleLower === cleanQ) score += 100;
      else if (titleLower.startsWith(cleanQ)) score += 80;
      else if (titleLower.includes(cleanQ)) score += 60;

      if (blockLower.includes(cleanQ)) score += 50;

      if (tagsArr.some(t => t.toLowerCase().includes(cleanQ))) score += 40;
      if (catLower.includes(cleanQ)) score += 30;
      if (descLower.includes(cleanQ)) score += 20;

      return { item, score };
    })
    .filter(res => res.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 6);

    if (matches.length === 0) {
      listEl.innerHTML = `
        <div style="padding: 1.25rem 1rem; text-align: center; color: var(--text-muted); font-size: 0.85rem;">
          <i class='bx bx-search' style="font-size: 1.4rem; display: block; margin-bottom: 0.35rem;"></i>
          No matching topics or roadmap nodes found for "<strong>${cleanQ}</strong>"
        </div>
      `;
      countEl.textContent = '0 matches';
      menu.style.display = 'block';
      selectedIndex = -1;
      return;
    }

    countEl.textContent = `${matches.length} match${matches.length > 1 ? 'es' : ''}`;
    listEl.innerHTML = matches.map((m, idx) => {
      const it = m.item;
      const titleHtml = highlightMatch(it.title, cleanQ);
      const catHtml = highlightMatch(it.category || 'Topic', cleanQ);
      const blockHtml = it.roadmap_block ? highlightMatch(it.roadmap_block, cleanQ) : '';

      return `
        <a href="${it.url || `/topic/${it.slug}`}" class="search-autocomplete-item" data-index="${idx}">
          <div class="search-autocomplete-main">
            <div class="search-autocomplete-top">
              <span class="search-autocomplete-title">${titleHtml}</span>
              <span class="search-autocomplete-badge">${catHtml}</span>
            </div>
            ${it.roadmap_block ? `
              <div class="search-autocomplete-sub">
                <i class='bx bx-link-external' style="color: #c084fc;"></i> Mapped Node: <strong style="color: #cbd5e1;">${blockHtml}</strong>
              </div>
            ` : ''}
          </div>
          <i class='bx bx-right-arrow-alt search-autocomplete-arrow'></i>
        </a>
      `;
    }).join('');

    menu.style.display = 'block';
    selectedIndex = -1;
  }

  searchInput.addEventListener('input', (e) => {
    const query = e.target.value;
    filterTopics(query.toLowerCase().trim());
    renderSuggestions(query);
  });

  searchInput.addEventListener('focus', (e) => {
    if (e.target.value.trim()) {
      renderSuggestions(e.target.value);
    }
  });

  // Keyboard navigation
  searchInput.addEventListener('keydown', (e) => {
    if (menu.style.display === 'none') return;

    const items = menu.querySelectorAll('.search-autocomplete-item');
    if (!items.length) return;

    if (e.key === 'ArrowDown') {
      e.preventDefault();
      selectedIndex = (selectedIndex + 1) % items.length;
      updateActiveItem(items);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      selectedIndex = (selectedIndex - 1 + items.length) % items.length;
      updateActiveItem(items);
    } else if (e.key === 'Enter') {
      if (selectedIndex >= 0 && items[selectedIndex]) {
        e.preventDefault();
        items[selectedIndex].click();
      }
    } else if (e.key === 'Escape') {
      menu.style.display = 'none';
      selectedIndex = -1;
    }
  });

  function updateActiveItem(items) {
    items.forEach((it, idx) => {
      if (idx === selectedIndex) {
        it.classList.add('active');
        it.scrollIntoView({ block: 'nearest' });
      } else {
        it.classList.remove('active');
      }
    });
  }

  document.addEventListener('click', (e) => {
    if (!searchBox.contains(e.target)) {
      menu.style.display = 'none';
      selectedIndex = -1;
    }
  });
}

/* --------------------------------------------------------------------------
   2. Category Pill Filtering & Pagination Reset
   -------------------------------------------------------------------------- */
function initCategoryFilters() {
  const pillBtns = document.querySelectorAll('.pill-btn');
  if (!pillBtns.length) return;

  pillBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      pillBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');

      const category = btn.getAttribute('data-category');
      const searchInput = document.getElementById('searchInput');
      const currentQuery = searchInput ? searchInput.value.toLowerCase().trim() : '';

      filterTopics(currentQuery, category);
    });
  });
}

function filterTopics(query = '', category = 'all') {
  const activePill = document.querySelector('.pill-btn.active');
  const activeCategory = category !== 'all' ? category : (activePill ? activePill.getAttribute('data-category') : 'all');

  filteredTopicsData = allTopicsData.filter(topic => {
    const title = (topic.title || '').toLowerCase();
    const desc = (topic.description || '').toLowerCase();
    const tags = (topic.tags || []).map(t => t.toLowerCase()).join(' ');
    const topicCategory = (topic.category || '').toLowerCase();

    const matchesQuery = !query || title.includes(query) || desc.includes(query) || tags.includes(query);
    const matchesCategory = activeCategory === 'all' || topicCategory === activeCategory.toLowerCase();

    return matchesQuery && matchesCategory;
  });

  currentPage = 1;
  renderPaginatedTopics();
}

/* --------------------------------------------------------------------------
   3. Grid / List View Toggle
   -------------------------------------------------------------------------- */
function initViewToggle() {
  const gridBtn = document.getElementById('gridViewBtn');
  const listBtn = document.getElementById('listViewBtn');
  const topicsGrid = document.getElementById('topicsGrid');

  if (!topicsGrid || !gridBtn || !listBtn) return;

  const savedView = localStorage.getItem('sd_archive_view') || 'grid';
  if (savedView === 'list') {
    topicsGrid.classList.add('list-view');
    listBtn.classList.add('active');
    gridBtn.classList.remove('active');
  }

  gridBtn.addEventListener('click', () => {
    topicsGrid.classList.remove('list-view');
    gridBtn.classList.add('active');
    listBtn.classList.remove('active');
    localStorage.setItem('sd_archive_view', 'grid');
  });

  listBtn.addEventListener('click', () => {
    topicsGrid.classList.add('list-view');
    listBtn.classList.add('active');
    gridBtn.classList.remove('active');
    localStorage.setItem('sd_archive_view', 'list');
  });
}

/* --------------------------------------------------------------------------
   4. Bookmarking Engine
   -------------------------------------------------------------------------- */
function initBookmarks() {
  const bookmarkBtns = document.querySelectorAll('.bookmark-btn');
  const savedBookmarks = JSON.parse(localStorage.getItem('sd_saved_topics') || '[]');

  bookmarkBtns.forEach(btn => {
    const topicId = btn.getAttribute('data-id');

    if (savedBookmarks.includes(topicId)) {
      btn.classList.add('saved');
      btn.innerHTML = "<i class='bx bxs-bookmark'></i>";
    }

    btn.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();

      let bookmarks = JSON.parse(localStorage.getItem('sd_saved_topics') || '[]');
      if (bookmarks.includes(topicId)) {
        bookmarks = bookmarks.filter(id => id !== topicId);
        btn.classList.remove('saved');
        btn.innerHTML = "<i class='bx bx-bookmark'></i>";
      } else {
        bookmarks.push(topicId);
        btn.classList.add('saved');
        btn.innerHTML = "<i class='bx bxs-bookmark'></i>";
      }
      localStorage.setItem('sd_saved_topics', JSON.stringify(bookmarks));
      updateSavedCount();
    });
  });

  updateSavedCount();
}

function updateSavedCount() {
  const savedCountEl = document.getElementById('savedCount');
  if (!savedCountEl) return;
  const bookmarks = JSON.parse(localStorage.getItem('sd_saved_topics') || '[]');
  savedCountEl.textContent = bookmarks.length;
}

/* --------------------------------------------------------------------------
   5. Code Snippet Copy-to-Clipboard
   -------------------------------------------------------------------------- */
function initCodeCopy() {
  const copyBtns = document.querySelectorAll('.copy-btn');

  copyBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const codeBlock = btn.closest('.code-block');
      const code = codeBlock ? codeBlock.querySelector('pre')?.textContent : '';

      if (code) {
        navigator.clipboard.writeText(code).then(() => {
          const origHtml = btn.innerHTML;
          btn.innerHTML = "<i class='bx bx-check'></i> Copied!";
          btn.style.color = '#4ade80';

          setTimeout(() => {
            btn.innerHTML = origHtml;
            btn.style.color = '';
          }, 2000);
        }).catch(err => {
          console.error('Clipboard copy failed: ', err);
        });
      }
    });
  });
}

/* --------------------------------------------------------------------------
   6. Dynamic Table of Contents Generator & Scroll Highlight
   -------------------------------------------------------------------------- */
function initTableOfContents() {
  const articleBody = document.querySelector('.article-body');
  const tocList = document.getElementById('tocList');
  if (!articleBody || !tocList) return;

  const headings = articleBody.querySelectorAll('h2, h3');
  if (!headings.length) {
    tocList.innerHTML = '<li class="toc-item"><a href="#" class="active">Overview</a></li>';
    return;
  }

  tocList.innerHTML = '';
  const sectionMap = [];
  const usedIds = new Map();

  headings.forEach((heading, idx) => {
    let rawId = heading.getAttribute('id');
    let baseId = rawId ? rawId.trim() : (heading.textContent.toLowerCase().trim().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || `section-${idx + 1}`);

    // Deduplicate duplicate heading IDs (e.g., multiple "Example" sections)
    let count = usedIds.get(baseId) || 0;
    let uniqueId = count === 0 ? baseId : `${baseId}-${count}`;
    usedIds.set(baseId, count + 1);

    heading.setAttribute('id', uniqueId);

    const isH3 = heading.tagName.toLowerCase() === 'h3';
    const li = document.createElement('li');
    li.className = isH3 ? 'toc-item toc-h3' : 'toc-item toc-h2';

    const a = document.createElement('a');
    a.setAttribute('href', `#${uniqueId}`);
    a.textContent = heading.textContent.trim();

    if (idx === 0) a.classList.add('active');

    li.appendChild(a);
    tocList.appendChild(li);

    sectionMap.push({ id: uniqueId, element: heading, link: a });
  });

  // Handle Hash Navigation on page load if URL contains hash fragment
  const currentHash = window.location.hash.replace('#', '');
  if (currentHash) {
    const targetMatch = sectionMap.find(s => s.id === currentHash);
    if (targetMatch) {
      setTimeout(() => {
        const offset = 100;
        const bodyRect = document.body.getBoundingClientRect().top;
        const elementRect = targetMatch.element.getBoundingClientRect().top;
        const offsetPosition = (elementRect - bodyRect) - offset;
        window.scrollTo({ top: offsetPosition, behavior: 'smooth' });

        sectionMap.forEach(s => s.link.classList.remove('active'));
        targetMatch.link.classList.add('active');
      }, 150);
    }
  }

  // Smooth scroll click handlers
  sectionMap.forEach(({ id, element, link }) => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const offset = 100;
      const bodyRect = document.body.getBoundingClientRect().top;
      const elementRect = element.getBoundingClientRect().top;
      const offsetPosition = (elementRect - bodyRect) - offset;

      window.scrollTo({
        top: offsetPosition,
        behavior: 'smooth'
      });

      if (history.pushState) {
        history.pushState(null, null, `#${id}`);
      }

      sectionMap.forEach(s => s.link.classList.remove('active'));
      link.classList.add('active');
    });
  });

  // ScrollSpy Listener: Highlight strictly the currently active section
  window.addEventListener('scroll', () => {
    let activeItem = sectionMap[0];
    const scrollPos = window.scrollY + 140;

    sectionMap.forEach(item => {
      if (scrollPos >= item.element.offsetTop) {
        activeItem = item;
      }
    });

    sectionMap.forEach(item => {
      if (item === activeItem) {
        item.link.classList.add('active');
      } else {
        item.link.classList.remove('active');
      }
    });
  });
}

// ==============================================================================
// WISHLIST & BOOKMARKS MANAGEMENT ENGINE
// ==============================================================================
function getWishlist() {
  try {
    return JSON.parse(localStorage.getItem('sd_user_wishlist') || '[]');
  } catch (e) {
    return [];
  }
}

function saveWishlist(list) {
  try {
    localStorage.setItem('sd_user_wishlist', JSON.stringify(list));
  } catch (e) {}
  updateWishlistHeaderBadge();
}

function isWishlisted(slug) {
  const list = getWishlist();
  return list.some(item => item.slug === slug);
}

function toggleWishlistItem(item) {
  let list = getWishlist();
  const index = list.findIndex(i => i.slug === item.slug);

  if (index >= 0) {
    list.splice(index, 1);
  } else {
    list.push(item);
  }

  saveWishlist(list);
  updateWishlistUI();
}

function removeWishlistItem(slug) {
  let list = getWishlist();
  list = list.filter(i => i.slug !== slug);
  saveWishlist(list);
  updateWishlistUI();
}

function clearAllWishlistItems() {
  if (confirm('Are you sure you want to clear your wishlist?')) {
    saveWishlist([]);
    updateWishlistUI();
  }
}

function updateWishlistHeaderBadge() {
  const list = getWishlist();
  const badge = document.getElementById('savedCount');
  if (badge) {
    badge.textContent = list.length;
  }
}

function openWishlistModal() {
  updateWishlistUI();
  const overlay = document.getElementById('wishlistModalOverlay');
  if (overlay) overlay.style.display = 'flex';
}

function closeWishlistModal() {
  const overlay = document.getElementById('wishlistModalOverlay');
  if (overlay) overlay.style.display = 'none';
}

function updateWishlistUI() {
  updateWishlistHeaderBadge();
  const container = document.getElementById('wishlistModalList');
  const totalText = document.getElementById('wishlistTotalText');
  if (!container) return;

  const list = getWishlist();
  if (totalText) totalText.textContent = `${list.length} saved item${list.length === 1 ? '' : 's'}`;

  if (list.length === 0) {
    container.innerHTML = `
      <div style="text-align: center; padding: 2.5rem 1rem; color: var(--text-muted);">
        <i class='bx bx-bookmark' style="font-size: 2.5rem; margin-bottom: 0.5rem; color: var(--text-muted); opacity: 0.5;"></i>
        <div style="font-size: 0.95rem; font-weight: 700; color: var(--text-primary); margin-bottom: 0.25rem;">Your Wishlist is Empty</div>
        <div style="font-size: 0.82rem; color: var(--text-secondary);">Click the bookmark icon on any article to save it to your wishlist.</div>
      </div>
    `;
    return;
  }

  let html = '';
  list.forEach(item => {
    html += `
      <div style="background: rgba(255,255,255,0.03); border: 1px solid var(--border-medium); border-radius: 8px; padding: 0.85rem 1rem; display: flex; align-items: center; justify-content: space-between; gap: 1rem;">
        <div style="flex: 1; min-width: 0;">
          <div style="display: flex; align-items: center; gap: 0.4rem; margin-bottom: 0.25rem;">
            <span class="card-cat-badge" style="font-size: 0.68rem; padding: 0.1rem 0.4rem;">${item.category || 'Article'}</span>
          </div>
          <a href="${item.url || '#'}" style="font-size: 0.92rem; font-weight: 700; color: var(--text-primary); text-decoration: none; display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" onmouseover="this.style.color='#38bdf8'" onmouseout="this.style.color='var(--text-primary)'">
            <i class='bx ${item.icon || 'bx-file'}' style="color: #38bdf8; margin-right: 0.3rem;"></i> ${item.title}
          </a>
        </div>
        <div style="display: flex; align-items: center; gap: 0.5rem; flex-shrink: 0;">
          <a href="${item.url || '#'}" class="drawer-full-btn" style="text-decoration: none; padding: 0.35rem 0.75rem; font-size: 0.78rem; font-weight: 600; border-radius: 6px;">Read</a>
          <button type="button" onclick="removeWishlistItem('${item.slug}')" title="Remove from Wishlist" style="width: 30px; height: 30px; border-radius: 6px; background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.3); color: #ef4444; cursor: pointer; display: inline-flex; align-items: center; justify-content: center;">
            <i class='bx bx-trash'></i>
          </button>
        </div>
      </div>
    `;
  });

  container.innerHTML = html;
}

document.addEventListener('DOMContentLoaded', () => {
  updateWishlistHeaderBadge();
});
