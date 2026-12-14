// 要素を取得する
const chatForm = document.getElementById("chatForm");           // ユーザー入力エリア
const userInput = document.getElementById("userInput");         // 入力フォーム
const chatContainer = document.getElementById("chatContainer"); // チャット履歴エリア
const quickChips = document.getElementById("quickChips");       // よくある質問エリア
const sendBtn = chatForm.querySelector(".chat-send-btn");      // 送信ボタン
// チャットのひな型を取得する
const userTemplate = document.getElementById("userBubbleTemplate");
const aiTemplate = document.getElementById("aiBubbleTemplate");
// 回答待ちフラグ（ true = 送信中、false = 入力可能 ）
let isSending = false;

// ボタン操作の「有効／無効」を切り替える
function setInputDisabled(disabled) {
    // 「送信」ボタンの切り替え
    if (sendBtn) {
        sendBtn.disabled = disabled;
    }
    // 「よくある質問」ボタンの切り替え
    if (quickChips) {
        const chipButtons = quickChips.querySelectorAll(".chip-btn");
        chipButtons.forEach(function (btn) {
            btn.disabled = disabled;
        });
    }
}
// ひな型から吹き出しを作ってテキストを入れる
function createBubbleFromTemplate(template, text) {
    // ひな形を丸ごとコピーする
    const clone = template.content.cloneNode(true);
    // ひな形からテキストを書き込む先の要素を取得しておく
    const textEl = clone.querySelector(".chat-style-speech-bubble-txt");
    textEl.textContent = text;
    // チャット履歴の一番下に追加する
    chatContainer.appendChild(clone);
    // テキストを書き込む先の要素を返す
    return textEl;
}
// チャット履歴にユーザーからの質問を表示し「・・・」で回答を待つ
async function handleQuestion(rawQuestion) {
    // 回答待ちなら、ここで終わり
    if (isSending) { return; }
    // 入力値の余分な空白を削除する
    const question = rawQuestion.trim();
    // 空ならここで終わり
    if (question === "") { return; }
    // 回答待ちフラグを「送信中」に切り替える
    isSending = true;
    // ボタン操作を「無効」に切り替える
    setInputDisabled(true);
    // ひな型から吹き出しを作ってテキストを入れる
    createBubbleFromTemplate(userTemplate, question);
    // 「・・・」で回答を待ち、テキストを書き込む先の要素を受け取っておく
    const aiTextEl = createBubbleFromTemplate(aiTemplate, "・・・");
    // 入力欄をクリアして、次に打ちやすいようにフォーカスを戻す
    userInput.value = "";
    userInput.focus();
    // チャット履歴のスクロールを一番下まで移動する
    chatContainer.scrollTop = chatContainer.scrollHeight;
    // 質問を送り、回答を受け取る
    try {
        // JSON形式で質問を送る
        const response = await fetch("/api/chat",{
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ question: question})
        });
        // ステータスコードが成功レスポンス以外なら、エラーを発生させる
        if (!response.ok) {
            throw new Error(`HTTPエラー: ${response.status}`);
        }
        // 回答データをJSON形式からオブジェクトに変換する
        const data = await response.json();
        // 「・・・」から回答文に書き換える
        aiTextEl.textContent = data.answer || "回答を取得できませんでした。";
    // 通信失敗やサーバーエラー時の表示 
    } catch (error) {
        console.error("チャット通信エラー:", error);
        aiTextEl.textContent = "通信中にエラーが発生しました。時間をおいて再度お試しください。";
    // すべての処理が終了したら
    } finally {
        // 回答待ちフラグを「入力可能」に切り替える
        isSending = false;
        // ボタン操作を「有効」に切り替える
        setInputDisabled(false);
        // チャット履歴のスクロールを一番下まで移動する
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }
    // 戻り値
    return aiTextEl;
}
// 「送信」が押されたら
chatForm.addEventListener("submit", function (event) {
    // ページの再読み込みを防ぐ
    event.preventDefault();
    // チャット履歴にユーザーからの質問を表示し「・・・」で回答を待つ
    handleQuestion(userInput.value);
});
// 「よくある質問」が押されたら
if (quickChips) {
    quickChips.addEventListener("click", function (event) {
        // クリックされた要素から、「よくある質問」の「ボタン」を探す
        const clickedChip = event.target.closest(".chip-btn");
        // 「よくある質問」の「ボタン」じゃなければ、ここで終わり
        if (!clickedChip) {return;}
        // クリックされた「ボタン」の属性値を取得する
        const question = clickedChip.dataset.question || clickedChip.textContent;
        // 「送信」が押されたときの処理を実行する
        handleQuestion(question);
    });
}