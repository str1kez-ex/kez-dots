# Share the bundled widgets and their styling across providers.
/^function formatBucketReset/,/^var EXPANDED_WIDTH/ {
  s/function formatBucketReset(bucket, loading)/function formatBucketReset(bucket, loading, providerName)/
  s/formatBucketReset(\(s.quota.[^,]*, s.quota.loading\))/formatBucketReset(\1, providerName)/
  /const ai = AiUsage.getDefault();/d
  s/const stats = createBinding(ai, "stats");/const stats = ai.binding ?? createBinding(ai, "stats");/
  s/open("ai-chats")/open(historyWindow)/
  s/"\([^"]*\)Codex\([^"]*\)"/`\1${providerName}\2`/g
  s/`Codex CLI/`${providerName} CLI/
  s/var AiTab = () => {/var AiTab = ({ ai = AiUsage.getDefault(), providerName = "Codex", historyWindow = "ai-chats" }) => {/
}
/^var AiChatsWindow = /,/^});$/ {
  s/var AiChatsWindow = /const createAiHistory = (ai, providerName, historyWindow) => /
  /const ai = AiUsage.getDefault();/d
  s/const stats = createBinding(ai, "stats");/const stats = ai.binding ?? createBinding(ai, "stats");/
  s/"ai-chats"/historyWindow/g
  s/"\([^"]*\)Codex\([^"]*\)"/`\1${providerName}\2`/g
  s/ Codex`/ ${providerName}`/
}
s/"ai-chats": AiChatsWindow,/"ai-chats": createAiHistory(AiUsage.getDefault(), "Codex", "ai-chats"),\n  "opencode-chats": createAiHistory(openCodeUsage, "OpenCode", "opencode-chats"),/
