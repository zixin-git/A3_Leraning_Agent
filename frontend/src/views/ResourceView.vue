<template>
  <div class="page resource-page">
    <el-card class="panel request-card">
      <template #header>
        <div class="header-line">
          <div>
            <strong>多智能体个性化资源工坊</strong>
            <p>统一读取学生画像，由 PlannerAgent 规划并调度六个专业资源智能体。</p>
          </div>
          <el-button type="primary" size="large" :loading="loading" @click="generate">启动六智能体协作</el-button>
        </div>
      </template>
      <el-form :model="requestForm" label-position="top" class="request-form">
        <el-form-item label="专业"><el-input v-model="requestForm.major" /></el-form-item>
        <el-form-item label="课程"><el-input v-model="requestForm.course" /></el-form-item>
        <el-form-item label="本次学习需求" class="need-field">
          <el-input v-model="requestForm.learning_need" type="textarea" :rows="2" placeholder="例如：希望通过图解和代码掌握反向传播" />
        </el-form-item>
      </el-form>
      <el-alert v-if="loading" type="info" :closable="false" show-icon title="六个资源智能体正在并行生成，完成后将自动进行质量审核与必要返工。" />
    </el-card>

    <el-card v-if="plan.core_topic" class="panel">
      <template #header>PlannerAgent 资源计划</template>
      <el-descriptions :column="3" border>
        <el-descriptions-item label="核心主题">{{ plan.core_topic }}</el-descriptions-item>
        <el-descriptions-item label="目标水平">{{ plan.target_level }}</el-descriptions-item>
        <el-descriptions-item label="学习偏好">{{ plan.preferred_style }}</el-descriptions-item>
      </el-descriptions>
    </el-card>

    <el-card v-if="trace.length" class="panel">
      <template #header>
        <div class="header-line"><span>可审计的智能体协作轨迹</span><el-tag>{{ traceId }}</el-tag></div>
      </template>
      <el-timeline>
        <el-timeline-item
          v-for="(event, index) in trace"
          :key="`${event.agent}-${index}`"
          :type="eventType(event.status)"
          :timestamp="`${event.duration_ms || 0} ms${event.retry_count ? ` · 返工${event.retry_count}次` : ''}`"
        >
          <strong>{{ event.agent }}</strong>
          <span class="trace-status">{{ event.status }}</span>
          <p>{{ event.message }}</p>
        </el-timeline-item>
      </el-timeline>
    </el-card>

    <div class="cards">
      <el-card v-for="item in resources" :key="`${item.id || item.resource_type}-${item.title}`" shadow="hover" class="resource-card">
        <template #header>
          <div class="resource-header">
            <div><el-tag effect="dark">{{ typeLabel(item.resource_type) }}</el-tag><strong>{{ item.title }}</strong></div>
            <el-progress type="circle" :width="58" :stroke-width="6" :percentage="qualityScore(item)" />
          </div>
        </template>

        <el-alert class="personalization" type="success" :closable="false" show-icon>
          <template #title><strong>为什么为我这样生成</strong></template>
          {{ item.personalization || "依据当前学生画像与知识短板生成" }}
        </el-alert>

        <div v-if="item.resource_type === 'mindmap'" class="mindmap" v-html="mindmapSvgs[item.id || item.resource_type]"></div>

        <template v-else-if="item.resource_type === 'video'">
          <video v-if="playableVideo(item)" controls :src="videoUrl(item)" class="video"></video>
          <div class="markdown-body" v-html="renderMarkdown(item.content)"></div>
        </template>

        <div v-else class="markdown-body" v-html="renderMarkdown(item.content)"></div>

        <el-divider />
        <div class="evidence">
          <div><strong>生成智能体：</strong>{{ item.agent_name || "历史资源" }}</div>
          <div><strong>知识点：</strong>{{ knowledgePoints(item).join("、") || "课程核心知识" }}</div>
          <div class="source-row">
            <strong>课程依据：</strong>
            <el-tag v-for="source in uniqueSources(item.sources)" :key="source" size="small" type="info">{{ source }}</el-tag>
          </div>
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import MarkdownIt from "markdown-it";
import mermaid from "mermaid";
import { nextTick, onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import { profileApi, resourceApi } from "../api";

const md = new MarkdownIt({ html: false, linkify: true, breaks: true });
mermaid.initialize({ startOnLoad: false, theme: "neutral", securityLevel: "strict" });

const loading = ref(false);
const resources = ref([]);
const trace = ref([]);
const traceId = ref("");
const plan = reactive({});
const mindmapSvgs = reactive({});
const requestForm = reactive({ major: "软件工程", course: "人工智能导论", learning_need: "希望针对我的知识短板，通过图解、分层练习和代码实验形成完整学习资料。" });

function renderMarkdown(text) { return md.render(String(text || "")); }
function typeLabel(type) { return ({ doc: "讲解文档", quiz: "分层练习", reading: "拓展阅读", mindmap: "思维导图", code: "代码实操", video: "教学视频" }[type] || type); }
function eventType(status) { return ({ completed: "success", warning: "warning", failed: "danger" }[status] || "primary"); }
function qualityScore(item) { return Number(item.quality_score || item.quality?.total || item.metadata?.quality?.total || 0); }
function knowledgePoints(item) {
  if (Array.isArray(item.knowledge_points)) return item.knowledge_points;
  try { return JSON.parse(item.knowledge_points || "[]"); } catch { return []; }
}
function uniqueSources(sources = []) { return [...new Set((sources || []).map((item) => item.source || item.source_name).filter(Boolean))]; }
function videoUrl(item) { return item.video_url || item.metadata?.video_url || ""; }
function playableVideo(item) { const url = videoUrl(item); return /^https?:\/\//.test(url) && !url.includes("example.com"); }

async function renderMindmaps() {
  await nextTick();
  for (const item of resources.value.filter((entry) => entry.resource_type === "mindmap")) {
    const key = item.id || item.resource_type;
    try {
      const id = `mindmap-${key}-${Date.now()}`.replace(/[^a-zA-Z0-9-]/g, "");
      const { svg } = await mermaid.render(id, String(item.content || ""));
      mindmapSvgs[key] = svg;
    } catch (error) {
      mindmapSvgs[key] = `<pre>${String(item.content || "思维导图生成失败")}</pre>`;
    }
  }
}

async function loadResources() {
  const [resourceRes, profileRes] = await Promise.all([resourceApi.list(), profileApi.get()]);
  if (resourceRes.code === 200) resources.value = resourceRes.data || [];
  if (profileRes.code === 200 && profileRes.data?.study_goal) requestForm.learning_need = profileRes.data.study_goal;
  await renderMindmaps();
}

async function generate() {
  loading.value = true;
  try {
    const res = await resourceApi.generate({ ...requestForm });
    if (res.code !== 200) return ElMessage.error(res.msg || "资源生成失败");
    resources.value = res.data.resource_list || [];
    trace.value = res.data.trace || [];
    traceId.value = res.data.trace_id || "";
    Object.assign(plan, res.data.plan || {});
    await renderMindmaps();
    ElMessage.success(`六类资源生成完成，共记录${trace.value.length}个协作事件`);
  } finally {
    loading.value = false;
  }
}

onMounted(loadResources);
</script>

<style scoped>
.resource-page { display: grid; gap: 18px; }
.header-line, .resource-header { display: flex; align-items: center; justify-content: space-between; gap: 20px; }
.header-line p { margin: 6px 0 0; color: #64748b; font-weight: normal; }
.request-form { display: grid; grid-template-columns: 1fr 1fr 2fr; gap: 16px; }
.need-field { grid-column: span 1; }
.cards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
.resource-card { min-width: 0; }
.resource-header > div:first-child { display: flex; align-items: center; gap: 10px; }
.personalization { margin-bottom: 18px; }
.markdown-body { max-height: 650px; overflow: auto; line-height: 1.75; }
.markdown-body :deep(pre) { overflow: auto; padding: 16px; border-radius: 12px; background: #0f172a; color: #e2e8f0; }
.mindmap { min-height: 360px; overflow: auto; display: grid; place-items: center; }
.mindmap :deep(svg) { max-width: 100%; height: auto; }
.video { width: 100%; max-height: 420px; border-radius: 14px; background: #0f172a; }
.trace-status { margin-left: 10px; color: #64748b; font-size: 12px; text-transform: uppercase; }
.el-timeline-item p { margin: 6px 0 0; color: #475569; }
.evidence { display: grid; gap: 8px; color: #475569; font-size: 13px; }
.source-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
@media (max-width: 1000px) { .cards, .request-form { grid-template-columns: 1fr; } }
</style>
