document.addEventListener("DOMContentLoaded", () => {
  // Tab Switching
  const tabBtns = document.querySelectorAll(".tab-btn");
  const tabPanes = document.querySelectorAll(".tab-pane");

  tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      tabBtns.forEach((b) => b.classList.remove("active"));
      tabPanes.forEach((p) => p.classList.remove("active"));

      btn.classList.add("active");
      const targetId = btn.getAttribute("data-tab");
      document.getElementById(targetId).classList.add("active");

      // Load tab-specific data
      if (targetId === "overview-tab") loadOverview();
      if (targetId === "runs-tab") loadRuns();
      if (targetId === "tasks-tab") loadTasksAndApprovals();
      if (targetId === "prefs-tab") loadPreferences();
    });
  });

  // Initial Load
  loadOverview();
  loadRuns();
  loadTasksAndApprovals();
  loadPreferences();

  // Polling every 10 seconds for real-time overview updates
  setInterval(loadOverview, 10000);
});

async function loadOverview() {
  try {
    const res = await fetch("/api/overview");
    const data = await res.json();
    if (data.status !== "success") return;

    document.getElementById("stat-pending").textContent = data.stats.pending_tasks;
    document.getElementById("stat-completed").textContent = data.stats.completed_tasks;
    document.getElementById("stat-urgent").textContent = data.stats.urgent_tasks;
    document.getElementById("stat-approvals").textContent = data.stats.pending_approvals;

    // Sub-agent roster
    const rosterContainer = document.getElementById("roster-list");
    rosterContainer.innerHTML = "";
    data.sub_agents_roster.forEach((sa) => {
      const el = document.createElement("div");
      el.className = "roster-item";
      el.innerHTML = `
        <div>
          <div class="roster-name">${sa.name}</div>
          <div class="roster-role">${sa.role}</div>
        </div>
        <span class="status-badge badge-active">${sa.status}</span>
      `;
      rosterContainer.appendChild(el);
    });

    // Schedule
    const scheduleContainer = document.getElementById("schedule-list");
    scheduleContainer.innerHTML = "";
    if (data.today_schedule && data.today_schedule.length > 0) {
      data.today_schedule.forEach((evt) => {
        const item = document.createElement("div");
        item.style.padding = "0.6rem 0";
        item.style.borderBottom = "1px solid var(--border-color)";
        item.innerHTML = `<b>${evt.summary}</b> <span style="color:var(--text-muted);font-size:0.8rem">(${evt.start})</span>`;
        scheduleContainer.appendChild(item);
      });
    } else {
      scheduleContainer.innerHTML = "<p style='color:var(--text-secondary)'>No upcoming events scheduled for today.</p>";
    }

    // Briefing preview
    document.getElementById("briefing-preview").innerHTML = data.latest_briefing_preview;
  } catch (err) {
    console.error("Failed to load overview:", err);
  }
}

async function loadRuns() {
  try {
    const res = await fetch("/api/agent-runs");
    const data = await res.json();
    const tbody = document.getElementById("runs-table-body");
    tbody.innerHTML = "";

    if (data.runs && data.runs.length > 0) {
      data.runs.forEach((r) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td><b>${r.agent_name}</b></td>
          <td>${r.query.length > 60 ? r.query.slice(0, 60) + "..." : r.query}</td>
          <td><span class="status-badge badge-completed">${r.status}</span></td>
          <td>${r.duration_ms}ms</td>
          <td>${(r.tools_used || []).join(", ") || "Direct Answer"}</td>
          <td><button class="btn btn-view" onclick="viewRunDetail('${r.id}')">View Tree</button></td>
        `;
        tbody.appendChild(tr);
      });
    } else {
      tbody.innerHTML = "<tr><td colspan='6' style='text-align:center;color:var(--text-secondary)'>No agent runs recorded yet.</td></tr>";
    }
  } catch (err) {
    console.error("Failed to load runs:", err);
  }
}

async function viewRunDetail(runId) {
  try {
    const res = await fetch(`/api/run-detail/${runId}`);
    const data = await res.json();
    if (data.status !== "success") return;

    const modal = document.getElementById("run-modal");
    const treeContainer = document.getElementById("modal-tree");
    document.getElementById("modal-agent").textContent = data.run.agent_name;
    document.getElementById("modal-query").textContent = `Query: "${data.run.query}"`;

    treeContainer.innerHTML = "";
    data.run.execution_tree.forEach((step) => {
      const stepEl = document.createElement("div");
      stepEl.className = "tree-step";
      stepEl.innerHTML = `
        <div class="step-num">${step.step}</div>
        <div class="step-body">
          <div class="step-actor">${step.actor}</div>
          <div class="step-action">${step.action}</div>
        </div>
      `;
      treeContainer.appendChild(stepEl);
    });

    modal.classList.add("active");
  } catch (err) {
    console.error("Failed to load run detail:", err);
  }
}

function closeRunModal() {
  document.getElementById("run-modal").classList.remove("active");
}

async function loadTasksAndApprovals() {
  try {
    // Tasks
    const resTasks = await fetch("/api/tasks");
    const dataTasks = await resTasks.json();
    const tasksBody = document.getElementById("tasks-table-body");
    tasksBody.innerHTML = "";

    if (dataTasks.tasks && dataTasks.tasks.length > 0) {
      dataTasks.tasks.forEach((t) => {
        const badgeClass = t.priority === "urgent" ? "badge-urgent" : "badge-pending";
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td><b>${t.title}</b></td>
          <td><span class="status-badge ${badgeClass}">${t.priority}</span></td>
          <td><span class="status-badge ${t.status === 'completed' ? 'badge-completed' : 'badge-pending'}">${t.status}</span></td>
          <td>${t.due_date ? t.due_date.slice(0, 16).replace("T", " ") : "None"}</td>
          <td>
            ${t.status === 'pending' ? `<button class="btn btn-approve" onclick="completeTask('${t.id}')">Done</button>` : '✅'}
          </td>
        `;
        tasksBody.appendChild(tr);
      });
    }

    // Approvals
    const resAppr = await fetch("/api/approvals");
    const dataAppr = await resAppr.json();
    const apprBody = document.getElementById("approvals-table-body");
    apprBody.innerHTML = "";

    if (dataAppr.approvals && dataAppr.approvals.length > 0) {
      dataAppr.approvals.forEach((a) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td><b>${a.action_type}</b></td>
          <td><pre style="font-size:0.75rem">${JSON.stringify(a.payload)}</pre></td>
          <td><span class="status-badge badge-pending">${a.status}</span></td>
          <td>
            <button class="btn btn-approve" onclick="decideApproval('${a.id}', 'approved')">Approve</button>
            <button class="btn btn-reject" onclick="decideApproval('${a.id}', 'rejected')">Reject</button>
          </td>
        `;
        apprBody.appendChild(tr);
      });
    } else {
      apprBody.innerHTML = "<tr><td colspan='4' style='text-align:center;color:var(--text-secondary)'>No pending approvals.</td></tr>";
    }
  } catch (err) {
    console.error("Failed to load tasks/approvals:", err);
  }
}

async function completeTask(taskId) {
  try {
    await fetch(`/api/tasks/${taskId}/complete`, { method: "POST" });
    loadTasksAndApprovals();
    loadOverview();
  } catch (err) {
    console.error("Failed to complete task:", err);
  }
}

async function decideApproval(approvalId, decision) {
  try {
    await fetch(`/api/approvals/${approvalId}/decide`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision }),
    });
    loadTasksAndApprovals();
    loadOverview();
  } catch (err) {
    console.error("Failed to decide approval:", err);
  }
}

async function loadPreferences() {
  try {
    const res = await fetch("/api/preferences");
    const data = await res.json();

    const topicsEl = document.getElementById("pref-topics");
    topicsEl.innerHTML = (data.monitored_topics || []).map((t) => `<span class="status-badge badge-completed" style="margin-right:0.4rem">${t}</span>`).join("") || "None";

    const watchlistEl = document.getElementById("pref-watchlists");
    watchlistEl.innerHTML = (data.watchlists || []).map((w) => `<span class="status-badge badge-active" style="margin-right:0.4rem">${w}</span>`).join("") || "None";
  } catch (err) {
    console.error("Failed to load preferences:", err);
  }
}
