const copy = document.querySelector("#copy-command");
const feedback = document.querySelector("#feedback");
const command = document.querySelector(".command code");
let timeout;
copy.addEventListener("click", async () => {
  const zh = document.documentElement.lang.startsWith("zh");
  try {
    await navigator.clipboard.writeText(command.textContent);
    feedback.textContent = zh ? "已复制" : "Copied";
  } catch {
    const range = document.createRange();
    range.selectNodeContents(command);
    const selection = getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    feedback.textContent = zh ? "请复制选中的命令" : "Copy selected text";
  }
  clearTimeout(timeout);
  timeout = setTimeout(() => {
    feedback.textContent = "";
  }, 2200);
});
