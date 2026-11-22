(() => {
  // Demo fixtures only. Real question responses must exclude answers and explanations.
  const mockQuestions = [
    {
      stem: "二进制数 101 对应的十进制数是多少？",
      options: ["4", "5", "6"], correct: 1,
      explanation: "101₂ = 1 × 2² + 0 × 2¹ + 1 × 2⁰ = 5。", topic: "二进制转十进制",
    },
    {
      stem: "十进制数 8 对应的二进制数是什么？",
      options: ["1000", "100", "1010"], correct: 0,
      explanation: "8 = 2³，只有从右数第 4 位为 1。", topic: "十进制转二进制",
    },
    {
      stem: "一个字节通常包含多少位？",
      options: ["4 位", "16 位", "8 位"], correct: 2,
      explanation: "本课程采用 1 字节等于 8 位的定义。", topic: "位与字节",
    },
    {
      stem: "十六进制数字 F 对应的十进制数是多少？",
      options: ["10", "15", "16"], correct: 1,
      explanation: "十六进制用 A 至 F 表示十进制的 10 至 15。", topic: "十六进制",
    },
    {
      stem: "4 位无符号二进制数能表示的最大值是多少？",
      options: ["15", "16", "31"], correct: 0,
      explanation: "最大值为 1111₂，即 2⁴ − 1 = 15。", topic: "无符号整数的范围",
    },
  ];
  const chapters = new Map([["0", []], ["1", mockQuestions]]);
  const find = (id) => document.getElementById(`quiz-${id}`);
  const panels = [find("chapters"), find("practice"), find("results")];
  const empty = find("empty");
  const error = find("error");
  const options = find("options");
  const numbers = find("numbers");
  const previous = find("previous");
  const next = find("next");
  const progress = find("progress");
  let questions = [];
  let answers = [];
  let current = 0;

  function show(panel, moveFocus = true) {
    for (const section of panels) section.hidden = section.id !== `quiz-${panel}`;
    if (moveFocus) find(`${panel}-title`).focus();
  }

  function updateProgress() {
    const answered = answers.filter((answer) => answer !== null).length;
    progress.max = questions.length;
    progress.value = answered;
    find("progress-text").textContent = `已答 ${answered} / ${questions.length} 题`;
    [...numbers.children].forEach((button, index) => {
      const done = answers[index] !== null;
      button.dataset.answered = String(done);
      button.setAttribute("aria-label", `第 ${index + 1} 题，${done ? "已答" : "未答"}`);
      if (index === current) button.setAttribute("aria-current", "step");
      else button.removeAttribute("aria-current");
    });
  }

  function openQuestion(index, moveFocus = true) {
    current = index;
    const question = questions[index];
    const stem = find("stem");
    stem.textContent = `第 ${index + 1} 题 · ${question.stem}`;
    options.replaceChildren(...question.options.map((text, optionIndex) => {
      const label = document.createElement("label");
      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = "quiz-option";
      radio.value = optionIndex;
      radio.checked = answers[index] === optionIndex;
      label.append(radio, text);
      return label;
    }));
    previous.disabled = index === 0;
    next.disabled = index === questions.length - 1;
    error.textContent = "";
    updateProgress();
    if (moveFocus) stem.focus();
  }

  function openChapter(id) {
    const items = chapters.get(id);
    if (!items?.length) {
      empty.textContent = items ? "本章暂无练习题，请选择其他章节。" : "找不到这个章节，请重新选择。";
      return;
    }
    empty.textContent = "";
    questions = items;
    answers = items.map(() => null);
    numbers.replaceChildren(...items.map((_, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = index + 1;
      button.addEventListener("click", () => openQuestion(index));
      return button;
    }));
    openQuestion(0, false);
    show("practice");
  }

  function showResults() {
    const correctCount = questions.filter((question, index) => question.correct === answers[index]).length;
    find("score").textContent = `答对 ${correctCount} / ${questions.length} 题`;
    find("review").replaceChildren(...questions.map((question, index) => {
      const item = document.createElement("li");
      const title = document.createElement("h3");
      const details = document.createElement("p");
      const explanation = document.createElement("p");
      const topic = document.createElement("p");
      const correct = question.correct === answers[index];
      title.textContent = `${correct ? "正确" : "错误"} · ${question.stem}`;
      details.textContent = `你的答案：${question.options[answers[index]]}。正确答案：${question.options[question.correct]}。`;
      explanation.textContent = question.explanation;
      topic.textContent = `知识点：${question.topic}`;
      item.append(title, details, explanation, topic);
      return item;
    }));
    show("results");
  }

  find("chapters").querySelectorAll("[data-chapter]").forEach((button) => {
    button.addEventListener("click", () => openChapter(button.dataset.chapter));
  });
  document.querySelectorAll(".quiz-page [data-quiz-back]").forEach((button) => {
    button.addEventListener("click", () => {
      if (!find("practice").hidden && answers.some((answer) => answer !== null)
          && !window.confirm("返回章节选择将清除本次作答。确定返回吗？")) return;
      show("chapters");
    });
  });
  previous.addEventListener("click", () => openQuestion(current - 1));
  next.addEventListener("click", () => openQuestion(current + 1));
  options.addEventListener("change", (event) => {
    answers[current] = Number(event.target.value);
    error.textContent = "";
    updateProgress();
  });
  find("form").addEventListener("submit", (event) => {
    event.preventDefault();
    const firstUnanswered = answers.indexOf(null);
    if (firstUnanswered !== -1) {
      const remaining = answers.filter((answer) => answer === null).length;
      openQuestion(firstUnanswered);
      error.textContent = `还有 ${remaining} 题未作答，请完成后再提交。`;
      return;
    }
    if (window.confirm("确定提交本次模拟练习吗？")) showResults();
  });
  show("chapters", false);
})();
