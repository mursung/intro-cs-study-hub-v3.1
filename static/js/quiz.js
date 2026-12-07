(() => {
  const page = document.querySelector(".quiz-page");
  if (!page) return;
  const find = (id) => document.getElementById("quiz-" + id);
  const params = new URLSearchParams(location.search);
  const names = { all: "全部题型", single: "单项选择", short_answer: "填空／简答", matching: "术语配对", essay: "综合应用" };
  const descriptions = { all: "完整练习本章或知识点的所有题型", single: "辨析概念，选择一个答案", short_answer: "写下思路，对照参考答案", matching: "从术语中找到对应的概念", essay: "读图、推演与综合理解" };
  let point = params.get("knowledge_id") || "";
  let kind = names[params.get("type")] ? params.get("type") : point ? "all" : "single";
  let pointChapter = params.get("chapter_id") || "";
  let knowledgeTitle = "";
  let chapters = [], questions = [], answers = [], results = [];
  let current = 0, busy = false, locked = false, activeTitle = "";

  function element(tag, text = "", className = "") {
    const node = document.createElement(tag);
    node.textContent = text;
    if (className) node.className = className;
    return node;
  }
  function button(text, action, className = "") {
    const node = element("button", text, className);
    node.type = "button";
    node.addEventListener("click", action);
    return node;
  }
  async function request(url, options = {}) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(url, { ...options, signal: controller.signal });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(data?.error?.message || "服务暂时不可用，请稍后重试。");
      if (!data || typeof data !== "object") throw new Error("数据格式异常，请重新加载。");
      return data;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("请求超时，请重试。");
      if (error instanceof TypeError) throw new Error("连接失败，请检查网站服务。");
      throw error;
    } finally { clearTimeout(timer); }
  }
  function show(panel, focus = true) {
    for (const name of ["chapters", "practice", "results"]) find(name).hidden = name !== panel;
    if (focus) find(panel + "-title").focus();
  }
  function answered(value) { return typeof value === "string" && value.trim().length > 0; }
  function updateProgress() {
    const count = answers.filter(answered).length;
    find("progress").max = questions.length;
    find("progress").value = count;
    find("progress-text").textContent = "已答 " + count + " / " + questions.length + " 题";
    [...find("numbers").children].forEach((node, index) => {
      node.dataset.answered = String(answered(answers[index]));
      node.setAttribute("aria-label", "第 " + (index + 1) + " 题，" + (answered(answers[index]) ? "已答" : "未答"));
      if (index === current) node.setAttribute("aria-current", "step");
      else node.removeAttribute("aria-current");
    });
  }
  function pictures(title, urls, open = false) {
    const details = element("details", "", "quiz-source-images");
    details.open = open;
    details.append(element("summary", title));
    for (const [index, url] of urls.entries()) {
      const link = element("a");
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener";
      link.setAttribute("aria-label", title + "第 " + (index + 1) + " 部分，打开大图");
      const img = element("img");
      img.src = url;
      img.alt = title + "第 " + (index + 1) + " 部分，可打开大图查看";
      img.loading = "lazy";
      link.append(img);
      details.append(link);
    }
    return details;
  }
  function openQuestion(index, focus = true) {
    if (index < 0 || index >= questions.length) return;
    current = index;
    const q = questions[index];
    const readOnly = locked || Boolean(results[index]);
    find("position").textContent = "第 " + (index + 1) + " / " + questions.length + " 题";
    find("question-kind").textContent = q.type_title;
    find("stem").textContent = q.qtype === "matching" ? "请选择与下面描述对应的术语" : q.stem;
    find("original").replaceChildren();
    if (q.prompt_images.length) find("original").append(pictures("原题与图表 · 可打开大图", q.prompt_images, q.show_original));
    find("context").replaceChildren();
    if (q.context_images?.length) find("context").append(pictures("本题参考：机器语言指令表", q.context_images));
    const note = q.grading_mode === "self_review" ? "本题请填写后对照参考答案自行核对，不计入自动正确率。" : "本题由后端自动判分。";
    find("question-note").textContent = q.has_erratum ? (q.grading_mode === "self_review" ? "原题有勘误，提交后可查看说明；本题不计入自动正确率。" : "原题有排版勘误，提交后可查看说明；本题仍可自动判分。") : note;
    const area = find("options");
    area.replaceChildren();
    if (q.qtype === "matching") {
      area.append(element("p", q.stem, "quiz-matching-stem"));
      const label = element("label", "对应术语", "quiz-answer-label");
      label.htmlFor = "quiz-term";
      const select = element("select");
      select.id = "quiz-term";
      select.name = "answer";
      select.disabled = readOnly;
      const placeholder = element("option", "请选择一个术语");
      placeholder.value = "";
      select.append(placeholder);
      for (const option of q.options) {
        const opt = element("option", option.text);
        opt.value = option.label;
        select.append(opt);
      }
      select.value = answers[index] || "";
      area.append(label, select);
    } else if (q.qtype === "single") {
      for (const option of q.options) {
        const label = element("label", "", "quiz-option");
        const radio = element("input");
        Object.assign(radio, { type: "radio", name: "answer", value: option.label, checked: answers[index] === option.label, disabled: readOnly });
        label.append(radio, element("span", option.label, "quiz-option-letter"), element("span", option.text));
        area.append(label);
      }
    } else {
      const label = element("label", "你的答案与思路", "quiz-answer-label");
      label.htmlFor = "quiz-written-answer";
      const input = element("textarea");
      Object.assign(input, { id: "quiz-written-answer", name: "answer", rows: 7, maxLength: 20000, value: answers[index] || "", disabled: readOnly });
      input.placeholder = "写下你的答案，多小问可逐行作答。提交后查看参考答案。";
      area.append(label, input);
    }
    find("previous").disabled = busy || index === 0;
    find("next").disabled = busy || index === questions.length - 1;
    find("check").disabled = busy || readOnly;
    find("feedback").replaceChildren();
    if (results[index]) renderInlineResult(results[index]);
    updateProgress();
    if (focus) find("stem").focus();
  }
  function renderInlineResult(result) {
    const area = find("feedback");
    const status = result.correct === null ? "请对照参考答案自评" : result.correct ? "回答正确" : "再看一遍，巩固这个知识点";
    area.append(element("h3", status), element("p", "参考答案　" + result.reference_answer, "quiz-reference"));
    if (result.explanation) area.append(element("p", result.explanation, "quiz-explanation"));
    if (result.review_notes) area.append(element("p", "勘误提示：" + result.review_notes, "quiz-erratum"));
    if (result.answer_images.length) area.append(pictures("原参考答案与图表", result.answer_images, questions[current].qtype === "essay"));
    if (result.correct === null) {
      const actions = element("div", "", "quiz-self-actions");
      const message = element("span", result.assessment ? "自评已保存" : "请选择自评结果", "quiz-review-status");
      const controls = ["mastered", "revisit"].map((assessment) => button(assessment === "mastered" ? "已掌握" : "需要再练", async () => {
        controls.forEach((b) => { b.disabled = true; });
        try {
          await request(page.dataset.reviewUrl, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ submission_id: result.submission_id, assessment }) });
          result.assessment = assessment;
          controls.forEach((b, index) => b.setAttribute("aria-pressed", String(["mastered", "revisit"][index] === assessment)));
          message.textContent = "自评已保存";
        } catch (error) { message.textContent = error.message; }
        finally { controls.forEach((b) => { b.disabled = false; }); }
      }));
      controls.forEach((b, index) => b.setAttribute("aria-pressed", String(["mastered", "revisit"][index] === result.assessment)));
      actions.append(...controls, message); area.append(actions);
    }
    const links = element("div", "", "quiz-knowledge-links");
    for (const link of result.knowledge_links) {
      const a = element("a", "回顾：" + link.title);
      a.href = link.url; a.target = "_blank"; a.rel = "noopener"; links.append(a);
    }
    area.append(links);
  }
  async function checkCurrent() {
    if (busy || results[current]) return;
    if (!answered(answers[current])) { find("error").textContent = "请先填写本题答案，再核对。"; return; }
    busy = true; find("check").disabled = true;
    find("error").textContent = "正在保存并核对本题…";
    try {
      results[current] = await request(page.dataset.submitUrl, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question_id: questions[current].id, answer: answers[current] }) });
      find("error").textContent = "";
    } catch (error) { find("error").textContent = error.message; }
    finally { busy = false; openQuestion(current, false); }
  }
  function countFor(chapter) { return kind === "all" ? chapter.question_count : chapter.type_counts[kind] || 0; }
  function renderChapters() {
    find("filter").hidden = !point;
    find("filter-text").textContent = point ? "正在筛选知识点：" + (knowledgeTitle || point) : "";
    [...find("types").children].forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.type === kind)));
    const selected = chapters.filter((c) => countFor(c) > 0 && (!point || c.code === pointChapter));
    find("chapters-title").textContent = names[kind] + " · 选择章节";
    find("chapter-list").replaceChildren(...selected.map((c) => {
      const node = button("", () => openChapter(c), "quiz-chapter");
      node.append(element("span", c.code === "tb12" ? "补充专题" : c.code === "demo" ? "演示题" : "第 " + Number(c.code.slice(2)) + " 章", "quiz-eyebrow"),
        element("span", c.title, "quiz-chapter-title"),
        element("span", countFor(c) + " 道 · " + names[kind] + (point ? " · 按知识点筛选" : ""), "quiz-chapter-meta"),
        element("span", "开始练习", "quiz-chapter-action"));
      return node;
    }));
    find("empty").textContent = selected.length ? descriptions[kind] : "这个题型暂时没有题目，可切换其他题型。";
  }
  async function openChapter(chapter) {
    if (busy) return;
    busy = true;
    find("chapters").setAttribute("aria-busy", "true");
    find("empty").textContent = "正在加载题目…";
    try {
      const url = new URL(page.dataset.chaptersUrl + "/" + encodeURIComponent(chapter.code) + "/questions", location.origin);
      if (kind !== "all") url.searchParams.set("type", kind);
      if (point) url.searchParams.set("knowledge_id", point);
      const data = await request(url);
      if (!Array.isArray(data.questions)) throw new Error("题目格式异常。");
      if (!data.questions.length) { find("empty").textContent = "此知识点暂无这类题，请切换题型或查看全部知识点。"; return; }
      questions = data.questions;
      answers = questions.map(() => null);
      results = questions.map(() => null);
      locked = false;
      activeTitle = chapter.title;
      find("practice-title").textContent = data.knowledge_title || chapter.title;
      find("practice-kind").textContent = names[kind] + " · " + chapter.title;
      find("numbers").replaceChildren(...questions.map((_, index) => button(index + 1, () => { if (!busy) openQuestion(index); })));
      find("empty").textContent = "";
      find("error").textContent = "";
      find("submit").textContent = "提交练习";
      busy = false;
      openQuestion(0, false);
      show("practice");
    } catch (error) { find("empty").textContent = error.message; }
    finally { busy = false; find("chapters").removeAttribute("aria-busy"); }
  }
  async function loadChapters() {
    if (busy) return;
    busy = true;
    find("reload").hidden = true;
    try {
      const url = new URL(page.dataset.chaptersUrl, location.origin);
      if (point) url.searchParams.set("knowledge_id", point);
      const data = await request(url);
      chapters = data.chapters;
      knowledgeTitle = data.knowledge_title || "";
      const total = chapters.filter((c) => c.code !== "demo").reduce((n, c) => n + c.question_count, 0);
      find("bank-count").textContent = point ? "本知识点共 " + total + " 题 · 包含所有题型" : total + " 道正式题 · 另有 3 道演示题";
      const allTypes = [{ code: "all", title: "全部题型", question_count: chapters.reduce((n, c) => n + c.question_count, 0) }, ...data.types];
      find("types").replaceChildren(...allTypes.map((t) => {
        const node = button("", () => { if (busy) return; kind = t.code; renderChapters(); }, "quiz-type");
        node.dataset.type = t.code;
        node.append(element("strong", t.title), element("span", t.question_count + " 题"), element("small", descriptions[t.code]));
        return node;
      }));
      renderChapters();
    } catch (error) { find("empty").textContent = error.message; find("reload").hidden = false; }
    finally { busy = false; }
    const requested = chapters.find((c) => c.code === pointChapter);
    if (requested) await openChapter(requested);
    else if (pointChapter) find("empty").textContent = "这个章节尚无对应题目，请选择其他章节。";
  }
  function showResults() {
    const auto = results.filter((r) => r.grading_mode === "automatic");
    const correct = auto.filter((r) => r.correct).length;
    const pending = results.length - auto.length;
    find("score").textContent = activeTitle + " · 完成 " + questions.length + " 题。" + (auto.length ? "自动判分 " + auto.length + " 题，答对 " + correct + " 题。" : "") + (pending ? "另有 " + pending + " 题请对照参考答案自评。" : "");
    find("percent").textContent = auto.length ? Math.round(correct / auto.length * 100) + "%" : "自评";
    find("percent").setAttribute("aria-label", auto.length ? "自动判分题正确率" : "本次练习自行核对");
    find("review").replaceChildren(...questions.map((q, index) => {
      const result = results[index];
      const item = element("li", "", "quiz-review-item");
      const manual = result.grading_mode === "self_review";
      item.append(element("span", manual ? "对照参考答案" : result.correct ? "回答正确" : "需要巩固", manual ? "quiz-self" : result.correct ? "quiz-correct" : "quiz-incorrect"),
        element("h3", (index + 1) + ". " + q.stem));
      const choiceText = (value) => { const option = q.options.find((o) => o.label === value); return option ? (q.qtype === "matching" ? option.text : value + " · " + option.text) : value; };
      item.append(element("p", "你的答案　" + choiceText(answers[index]), "quiz-your-answer"),
        element("p", "参考答案　" + result.reference_answer, "quiz-reference"));
      if (result.explanation) item.append(element("p", result.explanation, "quiz-explanation"));
      if (result.review_notes) item.append(element("p", "勘误提示：" + result.review_notes, "quiz-erratum"));
      if (result.answer_images.length) item.append(pictures("查看原参考答案与图表", result.answer_images, q.qtype === "essay"));
      if (manual) {
        const actions = element("div", "", "quiz-self-actions");
        const status = element("span", result.assessment ? "自评已保存" : "请选择自评结果", "quiz-review-status");
        const ratingButtons = ["mastered", "revisit"].map((assessment) => button(assessment === "mastered" ? "已掌握" : "需要再练", async () => {
          ratingButtons.forEach((b) => { b.disabled = true; });
          try {
            await request(page.dataset.reviewUrl, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ submission_id: result.submission_id, assessment }) });
            result.assessment = assessment;
            ratingButtons.forEach((b, i) => b.setAttribute("aria-pressed", String(["mastered", "revisit"][i] === assessment)));
            status.textContent = "自评已保存";
          } catch (error) { status.textContent = error.message; }
          finally { ratingButtons.forEach((b) => { b.disabled = false; }); }
        }));
        ratingButtons.forEach((b, i) => b.setAttribute("aria-pressed", String(["mastered", "revisit"][i] === result.assessment)));
        actions.append(...ratingButtons, status);
        item.append(actions);
      }
      const links = element("div", "", "quiz-knowledge-links");
      for (const link of result.knowledge_links) {
        const a = element("a", "回顾：" + link.title);
        a.href = link.url; a.target = "_blank"; a.rel = "noopener";
        a.setAttribute("aria-label", "回顾：" + link.title + "，在新标签页打开并保留本次结果");
        links.append(a);
      }
      item.append(links, element("p", "题目来源　" + (result.source_page || "旧版演示题"), "quiz-source"));
      return item;
    }));
    show("results");
  }
  async function submit() {
    if (busy) return;
    busy = true; locked = true;
    find("practice").setAttribute("aria-busy", "true");
    find("submit").disabled = true;
    document.querySelectorAll(".quiz-page [data-quiz-back]").forEach((b) => { b.disabled = true; });
    openQuestion(current, false);
    try {
      for (let index = 0; index < questions.length; index++) {
        if (results[index]) continue;
        find("error").textContent = "正在保存作答 " + (index + 1) + " / " + questions.length + "…";
        const result = await request(page.dataset.submitUrl, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question_id: questions[index].id, answer: answers[index] }),
        });
        if (result.question_id !== questions[index].id || !["automatic", "self_review"].includes(result.grading_mode)
            || result.grading_mode === "automatic" && typeof result.correct !== "boolean") throw new Error("判分数据异常，请重试。");
        results[index] = result;
      }
      find("error").textContent = "";
      showResults();
    } catch (error) {
      find("error").textContent = error.message + " 已保留答案和成功结果，点击“重试未完成提交”继续。";
      find("submit").textContent = "重试未完成提交";
    } finally {
      busy = false; find("submit").disabled = false;
      find("practice").removeAttribute("aria-busy");
      document.querySelectorAll(".quiz-page [data-quiz-back]").forEach((b) => { b.disabled = false; });
      openQuestion(current, false);
    }
  }
  find("form").addEventListener("submit", (event) => {
    event.preventDefault();
    if (busy) return;
    if (locked) { submit(); return; }
    const missing = answers.findIndex((a) => !answered(a));
    if (missing !== -1) { openQuestion(missing); find("error").textContent = "请完成剩余 " + answers.filter((a) => !answered(a)).length + " 题后提交。"; return; }
    find("confirm").showModal();
  });
  find("confirm").addEventListener("close", () => { if (find("confirm").returnValue === "submit") submit(); });
  find("previous").addEventListener("click", () => { if (!busy) openQuestion(current - 1); });
  find("next").addEventListener("click", () => { if (!busy) openQuestion(current + 1); });
  function capture(event) {
    if (locked || busy || results[current] || event.target.name !== "answer") return;
    answers[current] = event.target.value;
    find("error").textContent = "";
    updateProgress();
  }
  find("options").addEventListener("input", capture);
  find("options").addEventListener("change", capture);
  find("check").addEventListener("click", checkCurrent);
  document.querySelectorAll(".quiz-page [data-quiz-back]").forEach((b) => b.addEventListener("click", () => {
    if (busy) return;
    if (!find("practice").hidden && answers.some(answered) && !window.confirm("返回将结束本次练习，确定继续吗？")) return;
    show("chapters"); renderChapters();
  }));
  find("clear-filter").addEventListener("click", () => { point = ""; pointChapter = ""; history.replaceState(null, "", "/quiz"); loadChapters(); });
  find("reload").addEventListener("click", loadChapters);
  loadChapters();
})();
