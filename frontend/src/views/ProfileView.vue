<template>
  <div class="page profile-grid">
    <el-card class="panel chat-panel">
      <template #header>
        <div class="panel-head">
          <div>
            <strong>对话式画像构建</strong>
            <p>通过多轮问答采集专业背景、课程目标、知识短板和资源偏好，再自动整理成结构化学习画像。</p>
          </div>
          <el-tag type="success">{{ completedCount }}/{{ prompts.length }} 已采集</el-tag>
        </div>
      </template>

      <div class="messages">
        <div v-for="(item, index) in messages" :key="index" :class="['msg', item.role]">
          <div class="msg-role">{{ item.role === "assistant" ? "画像助手" : "我" }}</div>
          <div>{{ item.content }}</div>
        </div>
      </div>

      <div v-if="currentPrompt" class="prompt-card">
        <div class="prompt-label">{{ currentPrompt.label }}</div>
        <div class="prompt-text">{{ currentPrompt.question }}</div>
      </div>

      <div v-else class="prompt-card followup-card">
        <div class="prompt-label">补充说明</div>
        <div class="prompt-text">你可以继续补充新的情况。右侧预览会先同步，点击“生成画像”后会把这些信息正式写入画像。</div>
      </div>

      <el-input
        v-model="draft"
        type="textarea"
        :rows="4"
        resize="none"
        placeholder="输入你的当前回答，按 Ctrl+Enter 发送"
        @keydown.ctrl.enter.prevent="sendMessage"
      />

      <div class="actions">
        <el-button @click="resetConversation">重新开始</el-button>
        <el-button @click="sendMessage">发送回答</el-button>
        <el-button type="primary" :loading="loading" :disabled="!canGenerate" @click="createProfile">
          生成画像
        </el-button>
      </div>

      <el-progress v-if="loading" :percentage="progress" striped striped-flow />
    </el-card>

    <div class="profile-side">
      <el-card class="panel">
        <template #header>画像摘要与关键档案</template>
        <el-alert
          :title="previewSummary"
          type="info"
          :closable="false"
          show-icon
        />
        <div class="summary-grid">
          <div class="summary-item">
            <span>专业</span>
            <strong>{{ previewProfile.major }}</strong>
          </div>
          <div class="summary-item">
            <span>目标课程</span>
            <strong>{{ previewProfile.target_course }}</strong>
          </div>
          <div class="summary-item">
            <span>困难场景</span>
            <strong>{{ previewProfile.challenge_scene }}</strong>
          </div>
          <div class="summary-item">
            <span>资源偏好</span>
            <strong>{{ previewProfile.preferred_resource }}</strong>
          </div>
        </div>
      </el-card>

      <el-card class="panel">
        <template #header>
          <div class="radar-head">
            <span>六维画像雷达图</span>
            <small>当前展示的是各维度信息清晰度，不是考试分数</small>
          </div>
        </template>
        <div ref="chartRef" class="radar"></div>
        <el-descriptions :column="1" border>
          <el-descriptions-item v-for="field in radarFields" :key="field.key" :label="field.label">
            {{ previewProfile[field.key] }}
          </el-descriptions-item>
        </el-descriptions>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import * as echarts from "echarts";
import { ElMessage } from "element-plus";
import { profileApi } from "../api";

const DEFAULT_VALUE = "待进一步观察";

const prompts = [
  { id: "major", label: "专业背景", question: "你现在的专业或方向是什么？如果这门课和你的专业结合很紧，也可以一起说。" },
  { id: "target_course", label: "目标课程", question: "你这次主要想针对哪门课或哪一章节来学？" },
  { id: "knowledge_level", label: "基础情况", question: "你现在的基础大概在哪个水平？哪些概念已经会，哪些还不稳？" },
  { id: "weak_points", label: "知识短板", question: "你最容易卡住的知识点是什么？可以具体到一个概念、公式或题型。" },
  { id: "study_goal", label: "学习目标", question: "你希望在多长时间内达到什么结果？例如应付考试、完成作业、能讲清楚原理或能写实验。" },
  { id: "study_style", label: "学习方式", question: "你更适合什么学习方式？图解、案例、分层练习、视频、代码实操都可以说。" },
  { id: "study_time_prefer", label: "时间偏好", question: "你一般什么时候学习效率最高？每天大概能投入多久？" },
  { id: "course_progress", label: "课程进度", question: "你这门课现在学到哪里了？如果有作业、实验或考试节点，也可以顺带说。" },
  { id: "challenge_scene", label: "困难场景", question: "你最常在哪种场景下觉得难？比如看公式、看图、写代码、做题、听课跟不上。" },
  { id: "preferred_resource", label: "资源偏好", question: "后面生成学习资源时，你最想优先看到哪几类？" },
];

const radarFields = [
  { key: "knowledge_level", label: "知识基础" },
  { key: "study_style", label: "学习风格" },
  { key: "weak_points", label: "薄弱点" },
  { key: "study_goal", label: "学习目标" },
  { key: "study_time_prefer", label: "时间偏好" },
  { key: "course_progress", label: "课程进度" },
];

const loading = ref(false);
const progress = ref(0);
const draft = ref("");
const currentIndex = ref(0);
const chartRef = ref(null);
const messages = ref([]);
const answerMap = reactive({});
const extraNotes = ref([]);
const profile = reactive({});

const currentPrompt = computed(() => prompts[currentIndex.value] || null);
const completedCount = computed(() => prompts.filter((item) => answerMap[item.id]).length);
const canGenerate = computed(() => completedCount.value > 0 || extraNotes.value.length > 0);

const previewProfile = computed(() => {
  const merged = {};

  for (const prompt of prompts) {
    const key = prompt.id;
    merged[key] = answerMap[key] || profile[key] || DEFAULT_VALUE;
  }

  merged.profile_summary = profile.profile_summary || DEFAULT_VALUE;
  return merged;
});

const previewSummary = computed(() => {
  const major = previewProfile.value.major;
  const course = previewProfile.value.target_course;
  const weak = previewProfile.value.weak_points;
  const style = previewProfile.value.study_style;

  const parts = [];
  if (major !== DEFAULT_VALUE) parts.push(`${major}方向学生`);
  if (course !== DEFAULT_VALUE) parts.push(`当前聚焦${course}`);
  if (weak !== DEFAULT_VALUE) parts.push(`主要短板是${weak}`);
  if (style !== DEFAULT_VALUE) parts.push(`偏好${style}式学习`);

  return parts.join("，") || "完成几轮回答后，这里会自动生成一句话画像摘要。";
});

function initConversation() {
  messages.value = [
    {
      role: "assistant",
      content: "我们从专业和课程开始。我会边聊边整理成学生画像，你不需要一次性全部写完。",
    },
    {
      role: "assistant",
      content: prompts[0].question,
    },
  ];
}

function normalizeText(text) {
  return String(text || "").trim();
}

function sendMessage() {
  const text = normalizeText(draft.value);
  if (!text) {
    ElMessage.warning("请输入当前回答");
    return;
  }

  messages.value.push({ role: "user", content: text });

  if (currentPrompt.value) {
    answerMap[currentPrompt.value.id] = text;
    currentIndex.value += 1;
    if (currentIndex.value < prompts.length) {
      messages.value.push({ role: "assistant", content: prompts[currentIndex.value].question });
    } else {
      messages.value.push({
        role: "assistant",
        content: "基础画像信息已经采集完成。后面你继续补充的内容，右侧会先预览，生成时也会一起纳入。",
      });
    }
  } else {
    extraNotes.value.push(text);
    messages.value.push({
      role: "assistant",
      content: "这条补充我记下了。下一次生成画像时，我会把它一起纳入更新。",
    });
  }

  draft.value = "";
}

function resetConversation() {
  draft.value = "";
  currentIndex.value = 0;
  extraNotes.value = [];
  Object.keys(answerMap).forEach((key) => delete answerMap[key]);
  initConversation();
}

function buildDialogue() {
  const baseLines = prompts
    .filter((item) => answerMap[item.id])
    .map((item) => `${item.label}：${answerMap[item.id]}`);

  const noteLines = extraNotes.value.map((item, index) => `补充说明${index + 1}：${item}`);
  return [...baseLines, ...noteLines].join("\n");
}

function keywordCount(text, keywords) {
  return keywords.reduce((count, keyword) => count + (text.includes(keyword) ? 1 : 0), 0);
}

function scoreByContent(key, value) {
  const text = String(value || "").trim();
  if (!text || text === DEFAULT_VALUE) return 18;

  let score = Math.min(72, 28 + text.length * 1.2);

  if (key === "knowledge_level") {
    if (/刚入门|零基础|不会/.test(text)) score += 4;
    if (/一般|还可以|基础较弱/.test(text)) score += 12;
    if (/扎实|较好|比较熟悉/.test(text)) score += 20;
  }

  if (key === "study_style") {
    score += keywordCount(text, ["图", "案例", "练习", "视频", "代码", "讲解"]) * 4;
  }

  if (key === "weak_points") {
    score += keywordCount(text, ["监督学习", "无监督学习", "反向传播", "公式", "推导", "做题", "代码"]) * 3;
  }

  if (key === "study_goal") {
    score += keywordCount(text, ["周", "天", "考试", "作业", "实验", "掌握", "完成"]) * 4;
  }

  if (key === "study_time_prefer") {
    score += keywordCount(text, ["晚上", "白天", "周末", "分钟", "小时"]) * 5;
  }

  if (key === "course_progress") {
    score += keywordCount(text, ["已学", "刚学完", "正在", "准备", "考试", "实验", "复盘"]) * 4;
  }

  return Math.max(18, Math.min(96, Math.round(score)));
}

function radarScores() {
  return radarFields.map((item) => scoreByContent(item.key, previewProfile.value[item.key]));
}

function drawRadar() {
  if (!chartRef.value) return;
  const chart = echarts.init(chartRef.value);
  chart.setOption({
    tooltip: {},
    radar: {
      indicator: radarFields.map((item) => ({ name: item.label, max: 100 })),
      radius: "62%",
    },
    series: [
      {
        type: "radar",
        data: [
          {
            value: radarScores(),
            name: "画像信息清晰度",
            areaStyle: { color: "rgba(14, 116, 144, 0.22)" },
            lineStyle: { color: "#0f766e" },
          },
        ],
      },
    ],
  });
}

async function loadProfile() {
  const res = await profileApi.get();
  if (res.code === 200 && res.data) {
    Object.assign(profile, res.data);
    await nextTick();
    drawRadar();
  }
}

async function createProfile() {
  const dialogue = buildDialogue();
  if (!dialogue) {
    ElMessage.warning("请先完成至少一轮对话");
    return;
  }

  loading.value = true;
  progress.value = 15;
  const timer = setInterval(() => {
    progress.value = Math.min(progress.value + 10, 92);
  }, 450);

  try {
    const res = await profileApi.create({ dialogue });
    if (res.code !== 200) {
      ElMessage.error(res.msg || "画像生成失败");
      return;
    }
    Object.assign(profile, res.data);
    messages.value.push({
      role: "assistant",
      content: `画像已生成：${res.data.profile_summary || "我已经把你的回答整理成结构化画像，并写入数据库。"}`,
    });
    await nextTick();
    drawRadar();
    ElMessage.success("画像生成成功");
  } finally {
    clearInterval(timer);
    progress.value = 100;
    loading.value = false;
  }
}

watch(previewProfile, async () => {
  await nextTick();
  drawRadar();
}, { deep: true });

onMounted(async () => {
  initConversation();
  await loadProfile();
});
</script>

<style scoped>
.profile-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: 24px;
}

.profile-side {
  display: grid;
  gap: 24px;
}

.panel-head,
.radar-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.panel-head p {
  margin: 6px 0 0;
  color: #64748b;
  font-weight: 400;
}

.radar-head small {
  color: #64748b;
  font-size: 12px;
  font-weight: 400;
}

.chat-panel :deep(.el-card__body) {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.messages {
  height: 390px;
  overflow: auto;
  padding: 18px;
  border-radius: 18px;
  background:
    radial-gradient(circle at top right, rgba(186, 230, 253, 0.8), transparent 34%),
    linear-gradient(180deg, #f8fafc 0%, #eff6ff 100%);
  border: 1px solid rgba(148, 163, 184, 0.2);
}

.msg {
  max-width: 88%;
  margin-bottom: 12px;
  padding: 12px 14px;
  border-radius: 16px;
  line-height: 1.7;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.05);
}

.msg-role {
  margin-bottom: 6px;
  font-size: 12px;
  color: #64748b;
}

.msg.assistant {
  background: #ffffff;
  border-top-left-radius: 6px;
}

.msg.user {
  margin-left: auto;
  background: #dcfce7;
  border-top-right-radius: 6px;
}

.prompt-card {
  padding: 16px;
  border-radius: 16px;
  background: #f8fafc;
  border: 1px dashed #94a3b8;
}

.followup-card {
  background: #f0fdf4;
  border-color: #86efac;
}

.prompt-label {
  font-size: 12px;
  color: #0f766e;
  margin-bottom: 6px;
}

.prompt-text {
  color: #0f172a;
  line-height: 1.7;
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-top: 16px;
}

.summary-item {
  padding: 14px;
  border-radius: 14px;
  background: #f8fafc;
  border: 1px solid rgba(148, 163, 184, 0.18);
}

.summary-item span {
  display: block;
  margin-bottom: 6px;
  font-size: 12px;
  color: #64748b;
}

.summary-item strong {
  color: #0f172a;
  line-height: 1.6;
}

.radar {
  height: 320px;
}

@media (max-width: 1000px) {
  .profile-grid {
    grid-template-columns: 1fr;
  }

  .summary-grid {
    grid-template-columns: 1fr;
  }

  .actions {
    flex-wrap: wrap;
  }
}
</style>
