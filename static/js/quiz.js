(() => {
  const page = document.querySelector(".quiz-page");
  const find = (id) => document.getElementById(`quiz-${id}`);
  const panels = ["chapters", "practice", "results"];
  let questions = [];
  let answers = [];
  let results = [];
  let current = 0;
  let busy = false;
  let locked = false;

  function element(tag, text, className) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  async function request(url, options = {}) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 12000);
    try {
      const response = await fetch(url, { ...options, signal: controller.signal });
      const data = await response.json().catch(() => null);
      if (!response.ok) throw new Error(data?.error?.message || `服务暂时不可用（${response.status}），请稍后重试。`);
      if (!data || typeof data !== "object") throw new Error("收到的数据格式异常，请联系组员检查接口。");
      return data;
    } catch (error) {
      if (error.name === "AbortError") throw new Error("请求超时，请检查网络后重试。");
      if (error instanceof TypeError) throw new Error("连接失败，请检查网络和服务是否已启动。");
      throw error;
    } finally {
      clearTimeout(timer);
    }
  }

  function show(panel, focus = true) {
    for (const name of panels) find(name).hidden = name !== panel;
    if (focus) find(`${panel}-title`).focus();
  }

  function updateProgress() {
    const count = answers.filter((answer) => answer !== null).length;
    find("progress").max = questions.length;
    find("progress").value = count;
    find("progress-text").textContent = `已答 ${count} / ${questions.length} 题`;
    [...find("numbers").children].forEach((button, index) => {
      const done = answers[index] !== null;
      button.dataset.answered = String(done);
      button.setAttribute("aria-label", `第 ${index + 1} 题，${done ? "已答" : "未答"}`);
      if (index === current) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
    });
  }

  function openQuestion(index, focus = true) {
    current = index;
    const question = questions[index];
    find("position").textContent = `第 ${index + 1} / ${questions.length} 题`;
    find("stem").textContent = question.stem;
    find("options").replaceChildren(...question.options.map((option) => {
      const label = element("label", "", "quiz-option");
      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = "quiz-option";
      radio.value = option.label;
      radio.checked = answers[index] === option.label;
      radio.disabled = locked;
      label.append(radio, element("span", option.label, "quiz-option-letter"), element("span", option.text));
      return label;
    }));
    find("previous").disabled = busy || index === 0;
    find("next").disabled = busy || index === questions.length - 1;
    updateProgress();
    if (focus) find("stem").focus();
  }

  async function openChapter(chapter) {
    if (busy) return;
    busy = true;
    find("chapters").setAttribute("aria-busy", "true");
    find("empty").textContent = "正在加载题目…";
    try {
      const url = `${page.dataset.chaptersUrl}/${encodeURIComponent(chapter.code)}/questions`;
      const data = await request(url);
      if (!Array.isArray(data.questions) || !data.chapter) throw new Error("题目格式异常，请重新加载。");
      if (!data.questions.length) {
        find("empty").textContent = "本章暂无题目，请选择其他章节。";
        return;
      }
      questions = data.questions;
      answers = questions.map(() => null);
      results = questions.map(() => null);
      locked = false;
      find("practice-title").textContent = data.chapter.title;
      find("numbers").replaceChildren(...questions.map((_, index) => {
        const button = element("button", index + 1);
        button.type = "button";
        button.addEventListener("click", () => { if (!busy) openQuestion(index); });
        return button;
      }));
      find("empty").textContent = "";
      find("error").textContent = "";
      find("submit").textContent = "提交练习";
      busy = false;
      openQuestion(0, false);
      show("practice");
    } catch (error) {
      find("empty").textContent = error.message;
    } finally {
      busy = false;
      find("chapters").removeAttribute("aria-busy");
    }
  }

  async function loadChapters() {
    if (busy) return;
    busy = true;
    find("reload").hidden = true;
    find("empty").textContent = "正在加载章节…";
    try {
      const data = await request(page.dataset.chaptersUrl);
      if (!Array.isArray(data.chapters)) throw new Error("章节格式异常，请重新加载。");
      const total = data.chapters.reduce((sum, chapter) => sum + chapter.question_count, 0);
      find("bank-count").textContent = `${data.chapters.length} 个章节 · ${total} 道题`;
      find("chapter-list").replaceChildren(...data.chapters.map((chapter) => {
        const button = element("button", "", "quiz-chapter");
        button.type = "button";
        button.append(element("span", chapter.title, "quiz-chapter-title"),
          element("span", `${chapter.question_count} 道单选题`, "quiz-chapter-meta"),
          element("span", "开始练习 →", "quiz-chapter-action"));
        button.addEventListener("click", () => openChapter(chapter));
        return button;
      }));
      find("empty").textContent = data.chapters.length ? "" : "题库正在整理，稍后再来看看。";
    } catch (error) {
      find("empty").textContent = error.message;
      find("reload").hidden = false;
    } finally {
      busy = false;
    }
  }

  function showResults() {
    const correct = results.filter((result) => result.correct).length;
    find("score").textContent = `共 ${questions.length} 题，答对 ${correct} 题。回看解析，巩固还不熟悉的知识。 `;
    find("percent").textContent = `${Math.round(correct / questions.length * 100)}%`;
    find("review").replaceChildren(...questions.map((question, index) => {
      const result = results[index];
      const item = element("li", "", "quiz-review-item");
      item.append(element("span", result.correct ? "回答正确" : "需要巩固", result.correct ? "quiz-correct" : "quiz-incorrect"),
        element("h3", `${index + 1}. ${question.stem}`));
      const choiceText = (value) => {
        const option = question.options.find((candidate) => candidate.label === value);
        return option ? `${value} · ${option.text}` : value;
      };
      item.append(element("p", `你的答案　${choiceText(answers[index])}`),
        element("p", `正确答案　${choiceText(result.correct_option)}`),
        element("p", result.explanation || "本题解析待补充。", "quiz-explanation"));
      if (result.knowledge_point) item.append(element("p", `知识点　${result.knowledge_point.title}`));
      if (result.source_page) item.append(element("p", `题目来源　${result.source_page}`, "quiz-source"));
      return item;
    }));
    show("results");
  }

  async function submit() {
    busy = true;
    locked = true;
    find("practice").setAttribute("aria-busy", "true");
    find("submit").disabled = true;
    document.querySelectorAll(".quiz-page [data-quiz-back]").forEach((button) => { button.disabled = true; });
    openQuestion(current, false);
    try {
      for (let index = 0; index < questions.length; index += 1) {
        if (results[index]) continue;
        find("error").textContent = `正在判分 ${index + 1} / ${questions.length}…`;
        const result = await request(page.dataset.submitUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question_id: questions[index].id, option: answers[index] }),
        });
        if (result.question_id !== questions[index].id || typeof result.correct !== "boolean"
            || !questions[index].options.some((option) => option.label === result.correct_option)) {
          throw new Error("判分数据异常，请联系组员检查接口。");
        }
        results[index] = result;
      }
      find("error").textContent = "";
      showResults();
    } catch (error) {
      find("error").textContent = `${error.message} 已保留答案与成功结果，点击“重试未完成判分”继续。`;
      find("submit").textContent = "重试未完成判分";
    } finally {
      busy = false;
      find("submit").disabled = false;
      find("practice").removeAttribute("aria-busy");
      document.querySelectorAll(".quiz-page [data-quiz-back]").forEach((button) => { button.disabled = false; });
      openQuestion(current, false);
    }
  }

  find("form").addEventListener("submit", (event) => {
    event.preventDefault();
    if (busy) return;
    if (locked) { submit(); return; }
    const missing = answers.indexOf(null);
    if (missing !== -1) {
      openQuestion(missing);
      find("error").textContent = `还有 ${answers.filter((answer) => answer === null).length} 题未答，请完成后提交。`;
      return;
    }
    find("confirm").showModal();
  });
  find("confirm").addEventListener("close", () => {
    if (find("confirm").returnValue === "submit") submit();
  });
  find("previous").addEventListener("click", () => openQuestion(current - 1));
  find("next").addEventListener("click", () => openQuestion(current + 1));
  find("options").addEventListener("change", (event) => {
    if (locked) return;
    answers[current] = event.target.value;
    find("error").textContent = "";
    updateProgress();
  });
  document.querySelectorAll(".quiz-page [data-quiz-back]").forEach((button) => {
    button.addEventListener("click", () => {
      if (busy) return;
      if (!find("practice").hidden && answers.some((answer) => answer !== null)
          && !window.confirm("返回章节将结束本次练习，确定继续吗？")) return;
      show("chapters");
    });
  });
  find("reload").addEventListener("click", loadChapters);
  loadChapters();
})();
