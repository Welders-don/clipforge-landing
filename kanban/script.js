// ── State ─────────────────────────────────────────────────────────────────────

const STORAGE_KEY = 'taskflow_tasks';

const defaultTasks = [
  { id: 1, title: 'Research competitor features', desc: 'Analyze top 5 competitors, list key differentiators', priority: 'high', label: 'design', col: 'backlog' },
  { id: 2, title: 'Define API endpoints', desc: '/users, /tasks, /projects — document in Swagger', priority: 'high', label: 'dev', col: 'backlog' },
  { id: 3, title: 'Design onboarding flow', desc: '', priority: 'medium', label: 'design', col: 'todo' },
  { id: 4, title: 'Set up CI/CD pipeline', desc: 'GitHub Actions → Vercel deploy', priority: 'medium', label: 'dev', col: 'todo' },
  { id: 5, title: 'Write unit tests for auth', desc: '', priority: 'low', label: 'qa', col: 'todo' },
  { id: 6, title: 'Build dashboard UI', desc: 'Charts, KPI cards, filter panel', priority: 'high', label: 'dev', col: 'inprogress' },
  { id: 7, title: 'Landing page copywriting', desc: 'Hero, features, pricing sections', priority: 'medium', label: 'design', col: 'inprogress' },
  { id: 8, title: 'Code review: user module', desc: '', priority: 'low', label: 'dev', col: 'review' },
  { id: 9, title: 'Brand identity v1', desc: 'Logo, color palette, type scale — approved by team', priority: 'medium', label: 'design', col: 'done' },
  { id: 10, title: 'Database schema', desc: '', priority: 'high', label: 'dev', col: 'done' },
];

let tasks = load();
let dragId = null;
let currentCol = null;
let nextId = Math.max(0, ...tasks.map(t => t.id)) + 1;

function load() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : defaultTasks;
  } catch {
    return defaultTasks;
  }
}

function save() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(tasks));
}

// ── Render ────────────────────────────────────────────────────────────────────

function render() {
  const cols = ['backlog', 'todo', 'inprogress', 'review', 'done'];
  cols.forEach(col => {
    const container = document.getElementById(`col-${col}`);
    const colTasks = tasks.filter(t => t.col === col);
    container.innerHTML = '';
    colTasks.forEach(t => container.appendChild(makeCard(t)));
    document.getElementById(`count-${col}`).textContent = colTasks.length;
  });
}

function makeCard(task) {
  const div = document.createElement('div');
  div.className = 'card';
  div.draggable = true;
  div.dataset.id = task.id;

  div.innerHTML = `
    <div class="card-top">
      <div class="card-title">${esc(task.title)}</div>
      <button class="card-delete" onclick="deleteTask(${task.id})" title="Delete">✕</button>
    </div>
    ${task.desc ? `<div class="card-desc">${esc(task.desc)}</div>` : ''}
    <div class="card-footer">
      <span class="card-label label-${task.label}">${task.label}</span>
      <div class="card-priority priority-${task.priority}">
        <div class="priority-dot"></div>
        ${task.priority}
      </div>
    </div>
  `;

  div.addEventListener('dragstart', () => {
    dragId = task.id;
    setTimeout(() => div.classList.add('dragging'), 0);
  });
  div.addEventListener('dragend', () => {
    div.classList.remove('dragging');
    dragId = null;
    document.querySelectorAll('.column').forEach(c => c.classList.remove('drag-over'));
  });

  return div;
}

function esc(str) {
  return str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// ── Drag & Drop ───────────────────────────────────────────────────────────────

function onDragOver(e) {
  e.preventDefault();
  const col = e.currentTarget.closest('.column');
  document.querySelectorAll('.column').forEach(c => c.classList.remove('drag-over'));
  if (col) col.classList.add('drag-over');
}

function onDrop(e, col) {
  e.preventDefault();
  document.querySelectorAll('.column').forEach(c => c.classList.remove('drag-over'));
  if (dragId === null) return;
  const task = tasks.find(t => t.id === dragId);
  if (task) { task.col = col; save(); render(); }
}

// ── CRUD ──────────────────────────────────────────────────────────────────────

function deleteTask(id) {
  tasks = tasks.filter(t => t.id !== id);
  save();
  render();
}

function createTask() {
  const title = document.getElementById('taskTitle').value.trim();
  if (!title) {
    document.getElementById('taskTitle').focus();
    return;
  }
  const task = {
    id: nextId++,
    title,
    desc: document.getElementById('taskDesc').value.trim(),
    priority: document.getElementById('taskPriority').value,
    label: document.getElementById('taskLabel').value,
    col: currentCol || 'backlog',
  };
  tasks.push(task);
  save();
  render();
  closeModal();
}

// ── Modal ─────────────────────────────────────────────────────────────────────

function openModal(col) {
  currentCol = col;
  document.getElementById('taskTitle').value = '';
  document.getElementById('taskDesc').value = '';
  document.getElementById('taskPriority').value = 'medium';
  document.getElementById('taskLabel').value = 'dev';
  document.getElementById('modalOverlay').classList.add('open');
  setTimeout(() => document.getElementById('taskTitle').focus(), 50);
}

function closeModal() {
  document.getElementById('modalOverlay').classList.remove('open');
}

document.getElementById('btnAddTask').addEventListener('click', () => openModal('backlog'));

document.addEventListener('keydown', e => {
  if (e.key === 'Escape') closeModal();
  if ((e.key === 'Enter') && document.getElementById('modalOverlay').classList.contains('open')) {
    if (e.target.tagName !== 'TEXTAREA') createTask();
  }
});

// filter buttons (visual only — full filter left as exercise)
document.querySelectorAll('.filter-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
  });
});

// ── Init ──────────────────────────────────────────────────────────────────────
render();
