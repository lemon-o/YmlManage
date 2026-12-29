<template>
  <!-- 1. 全屏安全认证/初始化层 (当且仅当 Docker 环境且未登录或未初始化时展示) -->
  <div v-if="authStatus.auth_required && (!authStatus.is_initialized || !authStatus.logged_in)" class="auth-fullscreen-container">
    <!-- 初始化界面：首次使用设置访问密码 -->
    <div v-if="!authStatus.is_initialized" class="auth-glass-card">
      <div class="auth-card-header">
        <div class="auth-badge-docker">
          <span class="live-dot-blue"></span>
          <span>Docker 容器运行环境</span>
        </div>
        <h2 class="auth-title">系统初始化设置</h2>
        <p class="auth-desc">
          检测到服务运行在 Docker 容器中。为防止公开端口未授权访问并保护您的节点与母本配置安全，请先设置系统访问密码。
        </p>
      </div>

      <el-form class="auth-form" label-position="top" @submit.prevent="handleInitPassword">
        <el-form-item label="设置访问密码">
          <el-input
            v-model="initPasswordForm.password"
            type="password"
            show-password
            placeholder="请输入管理员访问密码 (至少4位)"
            size="large"
            autofocus
          >
            <template #prefix><el-icon><Lock /></el-icon></template>
          </el-input>
        </el-form-item>
        <el-form-item label="确认访问密码">
          <el-input
            v-model="initPasswordForm.confirm_password"
            type="password"
            show-password
            placeholder="请再次输入以确认密码"
            size="large"
            @keyup.enter="handleInitPassword"
          >
            <template #prefix><el-icon><Check /></el-icon></template>
          </el-input>
        </el-form-item>

        <div v-if="authErrorMessage" class="auth-error-banner">
          {{ authErrorMessage }}
        </div>

        <button
          type="button"
          class="auth-submit-btn"
          :disabled="submittingAuth || !initPasswordForm.password || !initPasswordForm.confirm_password"
          @click="handleInitPassword"
        >
          <el-icon v-if="submittingAuth" class="is-loading"><Loading /></el-icon>
          <span>{{ submittingAuth ? '正在保存初始化设置...' : '完成初始化并进入系统' }}</span>
        </button>

        <div class="auth-footer-tip">
          <span class="tip-dot">•</span>
          <span>设置后密码将持久化保存在数据目录 (auth.json) 中，后续重启或更新容器保持生效。</span>
        </div>
      </el-form>
    </div>

    <!-- 登录界面：已初始化但尚未登录 -->
    <div v-else class="auth-glass-card">
      <div class="auth-card-header">
        <div class="auth-badge-docker">
          <span class="live-dot-green"></span>
          <span>安全保护已就绪</span>
        </div>
        <h2 class="auth-title">YmlManage 控制台</h2>
        <p class="auth-desc">
          已启用 Docker 容器安全防护，请输入访问密码以解锁控制面板。
        </p>
      </div>

      <el-form class="auth-form" label-position="top" @submit.prevent="handleLogin">
        <el-form-item label="访问密码">
          <el-input
            v-model="loginPassword"
            type="password"
            show-password
            placeholder="请输入访问密码"
            size="large"
            autofocus
            @keyup.enter="handleLogin"
          >
            <template #prefix><el-icon><Lock /></el-icon></template>
          </el-input>
        </el-form-item>

        <div v-if="authErrorMessage" class="auth-error-banner">
          {{ authErrorMessage }}
        </div>

        <button
          type="button"
          class="auth-submit-btn"
          :disabled="submittingAuth || !loginPassword"
          @click="handleLogin"
        >
          <el-icon v-if="submittingAuth" class="is-loading"><Loading /></el-icon>
          <span>{{ submittingAuth ? '身份验证中...' : '验证并进入控制台' }}</span>
        </button>

        <div class="auth-footer-tip">
          <span class="tip-dot">•</span>
          <span>若忘记密码，可在宿主机挂载的 data/auth.json 中重置或删除。</span>
        </div>
      </el-form>
    </div>
  </div>

  <!-- 2. 主系统界面 (本地免密环境 或 Docker环境已认证) -->
  <div v-else class="xui-app-container" :class="{ 'has-mobile-sticky-bar': hasFetched && selectedNodeIds.length > 0 }">
    <!-- 顶部导航栏 (已删除左上角 3X 徽标，呼吸感拉开) -->
    <header class="xui-top-header">
      <!-- 局域网访问地址胶囊 (在最顶部，支持一键点击复制) -->
      <div
        v-if="systemInfo.lan_ip && systemInfo.lan_ip !== '127.0.0.1'"
        class="lan-pill-btn"
        @click="copyLanUrl"
        :title="'点击复制局域网访问地址: ' + systemInfo.lan_url"
      >
        <span class="lan-live-dot"></span>
        <span class="lan-text"><span class="desktop-only-inline">局域网: </span>{{ systemInfo.lan_ip }}:{{ systemInfo.port }}</span>
      </div>

      <div class="header-brand-section">
        <div class="status-pill-3x">
          <span class="status-live-dot"></span>
          <span class="status-tip-text">母本已载入:</span>
          <span class="status-name-text">{{ currentProfile }}</span>
        </div>

        <div class="profile-select-inline">
          <span class="mobile-profile-dot"></span>
          <span class="inline-label">切换母本:</span>
          <el-select
            v-model="currentProfile"
            placeholder="请选择母本"
            size="small"
            style="width: 220px"
            @change="handleProfileChange"
          >
            <el-option
              v-for="p in profileList"
              :key="p.name"
              :label="p.name"
              :value="p.name"
            >
              <div class="select-row-flex">
                <span>{{ p.name }}</span>
                <span class="select-sub-info">({{ p.group_count }} 策略组)</span>
              </div>
            </el-option>
          </el-select>
        </div>
      </div>

      <!-- 右侧操作栏 (母本管理与常用源) -->
      <div class="header-action-section">
        <div class="header-nav-btns-row">
          <button class="xui-nav-btn" @click="openRemoteUploadDialog(currentProfile)" title="将当前编辑好的母本上传至指定设备 (SMB/FTP/WebDAV)">
            <el-icon><Upload /></el-icon>
            <span>上传至远程</span>
          </button>
          <button class="xui-nav-btn" @click="openProfileModal">
            <el-icon><Folder /></el-icon>
            <span>母本管理</span>
          </button>
          <button class="xui-nav-btn" @click="openSourceModal">
            <el-icon><Collection /></el-icon>
            <span>常用订阅源</span>
          </button>
          <template v-if="authStatus.auth_required">
            <button class="xui-nav-btn" @click="openChangePasswordDialog" title="修改 Docker 网页访问密码">
              <el-icon><Key /></el-icon>
              <span>修改密码</span>
            </button>
          </template>
        </div>
      </div>
    </header>

    <!-- 主工作区 (间距充裕，告别上下拥挤) -->
    <main class="xui-main-content">
      <!-- 订阅提取控制面板 (3X-UI 宽屏舒展卡片) -->
      <section class="xui-card-panel fetch-control-panel">
        <div class="panel-head-bar">
          <div class="panel-head-title-flex fetch-head-title-row">
            <span class="panel-head-title">
              <span class="desktop-only-inline">提取外部订阅节点并进行 URL Test 延迟测试</span>
              <span class="mobile-only-inline">订阅提取与测速</span>
            </span>
            <button
              type="button"
              class="mobile-fetch-opt-toggle"
              :class="{ active: mobileFetchSettingsOpen }"
              @click="mobileFetchSettingsOpen = !mobileFetchSettingsOpen"
            >
              <el-icon :size="13"><Setting /></el-icon>
              <span>测速接口</span>
            </button>
          </div>

          <div class="panel-head-right" :class="{ 'has-mobile-settings-open': mobileFetchSettingsOpen }">
            <div class="test-url-selector-wrap" :class="{ 'mobile-collapsed': !mobileFetchSettingsOpen }">
              <span class="quick-src-label">URL Test 接口:</span>
              <el-select
                v-model="activeTestUrl"
                placeholder="选取 URL Test 接口"
                size="small"
                class="header-test-select"
                @change="handleTestUrlChange"
              >
                <el-option
                  v-for="item in testUrlsList"
                  :key="item.url"
                  :label="item.name"
                  :value="item.url"
                >
                  <div class="test-url-option">
                    <span class="opt-name">{{ item.name }}</span>
                    <span class="opt-desc">{{ item.desc }}</span>
                  </div>
                </el-option>
              </el-select>
            </div>

            <div class="quick-source-wrap" v-if="savedSources.length > 0">
              <span class="quick-src-label">载入常用源:</span>
              <el-select
                v-model="selectedSourceId"
                placeholder="快速载入常用源"
                size="small"
                class="header-source-select"
                @change="applyQuickSource"
                clearable
              >
                <el-option
                  v-for="s in savedSources"
                  :key="s.id"
                  :label="s.name"
                  :value="s.id"
                />
              </el-select>
            </div>
          </div>
        </div>

        <div class="panel-inner-body">
          <div class="fetch-action-bar">
            <div class="fetch-input-group">
              <div class="fetch-input-field">
                <el-input
                  v-model="fetchUrl"
                  placeholder="请输入外部订阅链接 (支持 Clash YAML、Base64 或单节点链接)"
                  clearable
                  @keyup.enter="handleFetchNodes"
                >
                  <template #prefix>
                    <el-icon color="#8b949e"><Link /></el-icon>
                  </template>
                </el-input>
              </div>

              <button class="fetch-paste-btn" @click="pasteFromClipboard" title="从剪贴板粘贴">
                <el-icon><DocumentCopy /></el-icon>
              </button>
            </div>

            <button
              class="xui-primary-btn fetch-submit-btn"
              :disabled="fetching"
              @click="handleFetchNodes"
            >
              <el-icon :class="{ 'is-loading': fetching }"><Search /></el-icon>
              <span>{{ fetching ? 'URL Testing...' : '提取并测试' }}</span>
            </button>
          </div>

          <div class="panel-note-line" v-if="isDomesticTestUrl" style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
            <div style="display: flex; align-items: center; gap: 6px;">
              <span class="note-dot" style="background: #f59e0b;"></span>
              <span style="color: #f59e0b; font-weight: 500;">
                提示：当前选取了国内直连接口，海外节点访问属于【出海再回国】线路，延迟通常偏高(400~1000ms+)。建议切换为 Cloudflare 204 或 Google 204 测出海外节点真实物理延迟。
              </span>
            </div>
          </div>
        </div>
      </section>

      <!-- 手机端轻量状态概览条 (替代隐藏的4张指标卡片，零拥挤) -->
      <div class="mobile-quick-stats-bar">
        <button
          type="button"
          class="mqs-chip mqs-chip-profile"
          @click="handleOpenCurrentProfileGroups"
        >
          <el-icon :size="13" color="#58a6ff"><Files /></el-icon>
          <span>策略组 <strong>{{ currentGroups.length }}</strong> · 节点 {{ currentProxyCount }}</span>
        </button>

        <template v-if="hasFetched && totalRawCount > 0">
          <button
            type="button"
            class="mqs-chip"
            :class="{ 'mqs-active-green': activeNodePoolFilter === 'available' }"
            @click="activeNodePoolFilter = 'available'"
          >
            <span>可用 <strong>{{ aliveNodesCount }}</strong></span>
          </button>
          <button
            type="button"
            class="mqs-chip"
            :class="{ 'mqs-active': activeNodePoolFilter === 'all' }"
            @click="activeNodePoolFilter = 'all'"
          >
            <span>全部 <strong>{{ totalRawCount }}</strong></span>
          </button>
        </template>
      </div>

      <!-- 整体左右布局：左侧四张指标卡片，右侧【有效节点卡片池】 -->
      <div class="xui-workspace-split" :class="{ 'is-empty-nodes': !hasFetched || filteredNodes.length === 0 }">
        <!-- 左侧：四张指标卡片 -->
        <aside class="xui-metrics-sidebar" :class="{ 'is-empty-nodes': !hasFetched || filteredNodes.length === 0 }">
          <div
            class="xui-metric-box clickable-metric"
            @click="handleOpenCurrentProfileGroups"
            title="点击进入当前母本的策略组管理"
          >
            <div class="metric-top">
              <span class="m-title">当前母本</span>
              <el-icon color="#58a6ff"><Files /></el-icon>
            </div>
            <div class="m-val">{{ currentGroups.length }} <span class="m-unit">策略组</span></div>
            <div class="m-sub">母本当前包含 {{ currentProxyCount }} 个节点</div>
          </div>

          <div
            class="xui-metric-box"
            :class="{ 'clickable-metric': hasFetched && totalRawCount > 0, 'metric-active-tab': hasFetched && totalRawCount > 0 && activeNodePoolFilter === 'all' }"
            @click="hasFetched && totalRawCount > 0 && (activeNodePoolFilter = 'all')"
            :title="hasFetched && totalRawCount > 0 ? '点击显示所有提取的原始节点（包含失效/广告节点）' : '等待输入订阅链接并提取节点'"
          >
            <div class="metric-top">
              <span class="m-title">本次提取</span>
              <el-icon color="#a5b4fc"><Download /></el-icon>
            </div>
            <div class="m-val">{{ totalRawCount }} <span class="m-unit">个原始节点</span></div>
            <div class="m-sub" v-if="filteredCount > 0">
              已自动过滤 {{ filteredCount }} 个失效/广告
            </div>
            <div class="m-sub" v-else>等待输入订阅链接</div>
          </div>

          <div
            class="xui-metric-box"
            :class="{ 'clickable-metric': hasFetched && totalRawCount > 0, 'metric-active-tab': hasFetched && totalRawCount > 0 && activeNodePoolFilter === 'available' }"
            @click="hasFetched && totalRawCount > 0 && (activeNodePoolFilter = 'available')"
            :title="hasFetched && totalRawCount > 0 ? '点击只显示有效可用节点' : '等待输入订阅链接并提取节点'"
          >
            <div class="metric-top">
              <span class="m-title">有效可用</span>
              <el-icon color="#3fb950"><CircleCheck /></el-icon>
            </div>
            <div class="m-val text-green">{{ aliveNodesCount }} <span class="m-unit">可用</span></div>
            <div class="m-sub">经 NekoBox 同款 URL Test 验证存活</div>
          </div>

          <div
            class="xui-metric-box"
            :class="{ 'clickable-metric': selectedNodeIds.length > 0 }"
            @click="selectedNodeIds.length > 0 && openImportDrawer()"
            title="点击打开导入配置抽屉"
          >
            <div class="metric-top">
              <span class="m-title">已勾选待导入</span>
              <el-icon color="#79c0ff"><Upload /></el-icon>
            </div>
            <div class="m-val text-blue">{{ selectedNodeIds.length }} <span class="m-unit">个节点</span></div>
            <div class="m-sub">{{ selectedNodeIds.length > 0 ? '点击打开导入配置抽屉' : '可一键批量导入指定策略组' }}</div>
          </div>
        </aside>

        <!-- 右侧：【有效节点卡片池】 (或初始空白引导) -->
        <div class="xui-pool-main" :class="{ 'is-empty-nodes': !hasFetched || filteredNodes.length === 0 }">
      <!-- 节点卡片池 (优雅沉稳的选中配色，完美融入主题) -->
      <section class="xui-card-panel node-pool-panel" v-if="hasFetched">
        <div class="panel-head-bar">
          <div class="panel-head-title-flex">
            <span>{{ activeNodePoolFilter === 'all' ? '原始节点' : '有效节点' }}</span>
            <span class="panel-num-pill">{{ filteredNodes.length }}</span>
            <!-- 仅当订阅中同时包含前置与链式落地节点时，展示角色分流切换 -->
            <div v-if="hasLandingNodes" class="xui-mini-btn-group role-filter-group">
              <button
                class="m-btn"
                :class="{ 'm-btn-active': activeNodeRoleFilter === 'all' }"
                @click="activeNodeRoleFilter = 'all'"
                title="显示全部节点"
              >全部 {{ rawPoolNodes.length }}</button>
              <button
                class="m-btn"
                :class="{ 'm-btn-active': activeNodeRoleFilter === 'front' }"
                @click="activeNodeRoleFilter = 'front'"
                title="不带 dialer-proxy 的直连/前置中转节点"
              >前置节点 {{ frontNodesCount }}</button>
              <button
                class="m-btn"
                :class="{ 'm-btn-active': activeNodeRoleFilter === 'landing' }"
                @click="activeNodeRoleFilter = 'landing'"
                title="带 dialer-proxy 的链式住宅落地节点"
              >落地节点 {{ landingNodesCount }}</button>
            </div>
          </div>

          <div class="panel-head-actions">
            <!-- 排序切换按钮组 (延迟优先 / 默认顺序) -->
            <div class="xui-mini-btn-group pool-sort-group">
              <button
                class="m-btn"
                :class="{ 'm-btn-active': sortMode === 'delay' }"
                @click="setSortMode('delay')"
                title="延迟优先：按 URL Test 延迟由低到高排序"
              >延迟优先</button>
              <button
                class="m-btn"
                :class="{ 'm-btn-active': sortMode === 'default' }"
                @click="setSortMode('default')"
                title="默认排序：保持订阅原始顺序"
              >默认顺序</button>
            </div>

            <el-input
              v-model="searchKeyword"
              placeholder="搜索节点或协议..."
              size="small"
              clearable
              class="pool-search-input"
              style="width: 210px;"
            >
              <template #prefix>
                <el-icon color="#8b949e"><Search /></el-icon>
              </template>
            </el-input>

            <div class="xui-mini-btn-group pool-select-group">
              <button class="m-btn" @click="selectAll">全选</button>
              <button class="m-btn" @click="selectNone">取消</button>
              <button class="m-btn m-btn-highlight" @click="selectOnlyNew">仅选新节点</button>
            </div>

            <button
              class="xui-primary-btn desktop-import-btn"
              :disabled="selectedNodeIds.length === 0"
              @click="openImportDrawer"
            >
              <el-icon><Upload /></el-icon>
              <span>导入所选 ({{ selectedNodeIds.length }})</span>
            </button>
          </div>
        </div>

        <div class="panel-inner-body">
          <!-- 国家/地区筛选页签 + 按需实测真实落地按钮 -->
          <div v-if="basePoolNodes.length > 0" class="country-filter-tabs-bar">
            <button
              v-for="tab in availableCountryTabs"
              :key="tab.code"
              type="button"
              class="country-pill-tab"
              :class="{
                active: activeCountryFilter === tab.code,
                'mismatch-tab': tab.isMismatchTab
              }"
              :title="tab.isMismatchTab ? '筛选节点名称标注国家与实测落地出口国家不一致的节点' : `${tab.label} (${tab.count})`"
              @click="activeCountryFilter = tab.code"
            >
              <span v-if="tab.svg" class="country-tab-flag" v-html="tab.svg"></span>
              <span v-else-if="tab.flag" class="country-tab-emoji">{{ tab.flag }}</span>
              <span class="country-tab-label">{{ tab.label }}</span>
              <span class="country-tab-badge">{{ tab.count }}</span>
            </button>

            <button
              v-if="activeCountryFilter === 'MISMATCH'"
              type="button"
              class="country-pill-tab country-fix-btn"
              title="将当前「名实不符」页签下所有节点的名称与国旗修正为实测落地国家，并在末尾追加 -T 防止重名，自动归类到对应国家页签"
              @click="handleFixMismatchNodes"
            >
              <el-icon :size="13"><Edit /></el-icon>
              <span>修正并归类 ({{ filteredNodes.length }})</span>
            </button>
            <button
              v-else
              type="button"
              class="country-pill-tab country-probe-btn"
              :disabled="probingRealCountries"
              :title="selectedNodeIds.length > 0 ? `经由 Mihomo 实测已勾选的 ${selectedNodeIds.length} 个节点的真实出口落地国家` : '经由 Mihomo 实测当前列表有效节点的真实出口落地国家（不阻塞提取，按需执行）'"
              @click="handleProbeRealCountries"
            >
              <el-icon v-if="probingRealCountries" class="is-loading" :size="13"><Loading /></el-icon>
              <el-icon v-else :size="13"><Location /></el-icon>
              <span>{{ probingRealCountries ? '实测落地中...' : (selectedNodeIds.length > 0 ? `实测已选落地 (${selectedNodeIds.length})` : '实测真实落地') }}</span>
            </button>
          </div>

          <!-- 3X-UI 高质感节点卡片网格 -->
          <div class="xui-nodes-grid">
            <div
              v-for="node in filteredNodes"
              :key="node.id"
              class="xui-node-card"
              :class="{
                'card-selected': isNodeSelected(node.id),
                'card-existing': node.is_existing
              }"
              @click="toggleNodeSelection(node.id)"
            >
              <!-- 顶部：左上角纯国旗 + 节点名称(超长省略+Tooltip) + 状态 + 复选指示器 -->
              <div class="node-card-top-line">
                <div class="node-title-wrapper">
                  <!-- 左上角国旗 (无外层矩形底色/边框) -->
                  <span
                    v-if="getNodeLocation(node, ipLocationMap).code !== 'UN'"
                    class="node-card-flag"
                    :title="getNodeLocation(node, ipLocationMap).fullText"
                  >
                    <span
                      v-if="getNodeLocation(node, ipLocationMap).svg"
                      class="country-flag-svg"
                      v-html="getNodeLocation(node, ipLocationMap).svg"
                    ></span>
                    <span v-else class="loc-flag">{{ getNodeLocation(node, ipLocationMap).flag }}</span>
                  </span>

                  <!-- 节点名称超出省略号 + Tooltip 浮窗提示 -->
                  <el-tooltip
                    :content="node.name"
                    placement="top"
                    :show-after="300"
                    :enterable="false"
                  >
                    <span class="node-title-main">
                      {{ node.name }}
                    </span>
                  </el-tooltip>
                </div>

                <div class="card-top-right">
                  <span
                    v-if="isLandingNode(node)"
                    class="tag-landing-node"
                    :title="`链式落地节点 (dialer-proxy: ${node.raw?.['dialer-proxy'] || node['dialer-proxy']})`"
                  >
                    落地
                  </span>
                  <span v-if="node.is_existing" class="tag-in-master">
                    已导入
                  </span>
                  <!-- 未选中不显示，选中仅在右上角显示圆形里面一个√ -->
                  <div v-if="isNodeSelected(node.id)" class="circle-check-badge">
                    <el-icon :size="10"><Check /></el-icon>
                  </div>
                </div>
              </div>

              <!-- 底部：协议类型 + [实测不符提示] + [延迟标记] -->
              <div class="node-card-bottom-line">
                <span class="node-proto-label" :title="node.proto_display || node.type">{{ node.proto_display || node.type }}</span>

                <div class="node-metrics-tags">
                  <!-- 当节点名称标注国家与 Mihomo 实测落地国家不一致时，给出明确提醒 -->
                  <span
                    v-if="getNodeLocation(node, ipLocationMap).mismatch"
                    class="node-mismatch-pill"
                    :title="getNodeLocation(node, ipLocationMap).fullText"
                  >
                    实测: {{ getNodeLocation(node, ipLocationMap).text }}
                  </span>
                  <span
                    v-else-if="node.probe_failed"
                    class="node-probe-failed-pill"
                    title="该节点在实测落地国家时超时或未响应，当前仍按节点名称归类"
                  >
                    未测出
                  </span>
                  <!-- URL Test 真实延迟标记 (NekoBox 同款，点击可单节点重测) -->
                  <span
                    class="node-delay-pill clickable-delay"
                    :class="node.testing_delay ? 'delay-testing' : getDelayClass(node.delay)"
                    :title="node.testing_delay ? '正在重测真实延迟...' : (node.delay > 0 ? `${node.delay} ms (点击重新测速)` : (node.delay === -2 ? '已跳过测速，点击测试该节点延迟' : '点击重新测试该节点延迟'))"
                    @click.stop="handleTestSingleFetchedNodeDelay(node)"
                  >
                    <el-icon v-if="node.testing_delay" class="is-loading" style="margin-right: 2px;"><Loading /></el-icon>
                    {{ node.testing_delay ? '测速中' : (node.delay === -2 ? '未测速' : ((node.is_filtered && node.filter_reason) ? node.filter_reason : (node.delay > 0 ? `${node.delay} ms` : '超时'))) }}
                  </span>
                </div>
              </div>
            </div>
          </div>

          <div v-if="filteredNodes.length === 0" class="filter-empty-tip">
            没有符合搜索条件的节点
          </div>
        </div>
      </section>

      <!-- 初始空白引导 -->
      <div v-else class="xui-empty-guide">
        <div class="guide-circle-icon">
          <el-icon :size="26" color="#58a6ff"><Connection /></el-icon>
        </div>
        <h3 class="guide-title">等待提取节点</h3>
        <p class="guide-desc">粘贴外部订阅链接并点击「提取节点」，系统将自动执行 URL Test 探测延迟并精准剔除死节点</p>
      </div>
        </div>
      </div>
    </main>

    <!-- 导入策略组抽屉 (完全 3X-UI 暗黑定制) -->
    <el-drawer
      v-model="importDrawerVisible"
      title="配置导入目标策略组"
      direction="rtl"
      size="480px"
      class="xui-custom-drawer"
    >
      <div class="drawer-layout-body">
        <div class="drawer-target-card">
          <span class="target-title">目标母本：<strong>{{ currentProfile }}</strong></span>
          <span class="target-num">
            准备导入 {{ selectedNodeIds.length }} 个节点
            <template v-if="selectedRoleSummary.landing > 0 && selectedRoleSummary.front > 0">
              （前置 {{ selectedRoleSummary.front }} · 落地 {{ selectedRoleSummary.landing }}）
            </template>
            <template v-else-if="selectedRoleSummary.landing > 0">
              （均为链式落地节点）
            </template>
          </span>
        </div>

        <div v-if="selectedRoleSummary.landing > 0" class="drawer-landing-tip">
          导入链式落地节点时，系统将自动创建/复用 <code>🏠 住宅落地</code> 分组收纳这些节点，自动把 <code>dialer-proxy</code> 映射到 <code>♻️ 自动选择</code>，并将 <code>🏠 住宅落地</code> 追加到下方勾选的各分流组<strong>末尾</strong>（自动跳过 <code>♻️ 自动选择</code> 等测速中转组，避免死循环）。
        </div>

        <div class="drawer-form-section">
          <div class="section-header-row">
            <span>1. 勾选要注入的策略组 (proxy-groups)</span>
            <div class="header-fast-links">
              <button class="fast-link" @click="selectAllGroups">全选</button>
              <button class="fast-link" @click="clearAllGroups">清空</button>
            </div>
          </div>

          <div class="groups-select-scroll">
            <div v-if="currentGroups.length === 0" class="muted-text">
              母本未定义策略组，导入节点将保存在 proxies 列表中。
            </div>
            <el-checkbox-group v-model="selectedGroupNames" class="checkbox-col-stack">
              <div
                v-for="g in currentGroups"
                :key="g.name"
                class="group-row-item"
              >
                <el-checkbox :label="g.name" :value="g.name">
                  <span class="g-name-text">{{ g.name }}</span>
                  <span class="g-type-text">({{ g.type }})</span>
                </el-checkbox>
              </div>
            </el-checkbox-group>
          </div>
        </div>

        <div class="drawer-form-section">
          <div class="section-header-row">2. 同名节点处理策略</div>
          <el-radio-group v-model="overwriteOption" class="radio-vertical-stack">
            <el-radio :value="true">
              <span class="radio-main-txt">覆盖更新现有节点 (推荐)</span>
              <span class="radio-sub-txt">母本中已有同名节点时，更新其服务器/密钥等数据</span>
            </el-radio>
            <el-radio :value="false">
              <span class="radio-main-txt">跳过已存在节点</span>
              <span class="radio-sub-txt">仅导入母本中不存在的全新节点</span>
            </el-radio>
          </el-radio-group>
        </div>

        <div class="drawer-form-section">
          <div class="section-header-row">3. 安全快照备份</div>
          <div class="safe-callout-card">
            执行写入前，系统会自动在本地 <code>data/backups/</code> 生成带时间戳的快照副本。
          </div>
        </div>

        <div class="drawer-footer-row">
          <button class="xui-std-btn" @click="importDrawerVisible = false">取消</button>
          <button class="xui-primary-btn" :disabled="importing" @click="confirmImport">
            <el-icon v-if="importing" class="is-loading"><Loading /></el-icon>
            <span>{{ importing ? '写入中...' : '确认执行导入' }}</span>
          </button>
        </div>
      </div>
    </el-drawer>

    <!-- 母本管理弹窗 (完全 3X-UI 暗黑定制，消除割裂感) -->
    <el-dialog
      v-model="profileModalVisible"
      title="母本管理中心"
      width="960px"
      class="xui-custom-dialog"
    >
      <el-tabs v-model="profileActiveTab" class="xui-custom-tabs">
        <el-tab-pane label="母本列表" name="list">
          <!-- 桌面端表格 (大屏宽屏展示) -->
          <el-table :data="profileList" style="width: 100%" class="xui-custom-table desktop-only-table" stripe>
            <el-table-column prop="name" label="母本文件名" min-width="170">
              <template #default="{ row }">
                <span class="tbl-name-label" :class="{ 'is-active': row.name === currentProfile }">
                  {{ row.name }}
                  <span v-if="row.name === currentProfile" class="curr-badge">当前</span>
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="proxy_count" label="节点数" width="80" align="center" />
            <el-table-column prop="group_count" label="策略组数" width="90" align="center" />
            <el-table-column prop="updated_at" label="最后修改" width="170" align="center" />
            <el-table-column label="操作" width="340" align="right">
              <template #default="{ row }">
                <div class="row-actions-flex">
                  <el-button size="small" type="primary" link @click="switchProfile(row.name)">切换</el-button>
                  <el-button size="small" type="primary" link @click="openProfileEditor(row.name)">编辑</el-button>
                  <el-button size="small" link @click="openBackups(row.name)">快照({{ row.backup_count }})</el-button>
                  <el-button size="small" type="success" link @click="openRemoteUploadDialog(row.name)" title="上传到指定路径 (SMB/FTP/WebDAV)">上传</el-button>
                  <el-popconfirm title="确认删除此母本文件吗？" @confirm="handleDeleteProfile(row.name)">
                    <template #reference>
                      <el-button size="small" type="danger" link>删除</el-button>
                    </template>
                  </el-popconfirm>
                </div>
              </template>
            </el-table-column>
          </el-table>

          <!-- 手机端卡片列表 (零横向滚动，高亮【编辑】直接触达) -->
          <div class="mobile-only-cards profile-mobile-card-list">
            <div
              v-for="row in profileList"
              :key="row.name"
              class="profile-m-item"
              :class="{ 'is-current': row.name === currentProfile }"
            >
              <div class="pmi-head">
                <div class="pmi-title">
                  <span class="pmi-name">{{ row.name }}</span>
                  <span v-if="row.name === currentProfile" class="curr-badge">当前</span>
                </div>
                <div class="pmi-meta-tags">
                  <span class="pmi-tag">{{ row.proxy_count }} 节点</span>
                  <span class="pmi-tag">{{ row.group_count }} 策略组</span>
                </div>
              </div>

              <div class="pmi-time-row">
                <span class="pmi-time-label">修改时间: {{ row.updated_at || '刚刚' }}</span>
              </div>

              <div class="pmi-actions-row">
                <button class="pmi-btn pmi-btn-edit" @click="openProfileEditor(row.name)">
                  <el-icon><Edit /></el-icon>
                  <span>编辑</span>
                </button>
                <button
                  class="pmi-btn pmi-btn-switch"
                  :class="{ active: row.name === currentProfile }"
                  :disabled="row.name === currentProfile"
                  @click="switchProfile(row.name)"
                >
                  <el-icon><Check /></el-icon>
                  <span>{{ row.name === currentProfile ? '已载入' : '切换' }}</span>
                </button>
                <button class="pmi-btn pmi-btn-sub" @click="openBackups(row.name)">
                  <el-icon><DocumentCopy /></el-icon>
                  <span>快照({{ row.backup_count }})</span>
                </button>
                <button class="pmi-btn pmi-btn-sub" @click="openRemoteUploadDialog(row.name)" title="上传到远程路径">
                  <el-icon><Upload /></el-icon>
                  <span>上传</span>
                </button>
                <el-popconfirm title="确认删除此母本文件吗？" @confirm="handleDeleteProfile(row.name)">
                  <template #reference>
                    <button class="pmi-btn pmi-btn-danger">
                      <el-icon><Delete /></el-icon>
                      <span>删除</span>
                    </button>
                  </template>
                </el-popconfirm>
              </div>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="从链接下载母本" name="download">
          <el-form label-position="top">
            <el-form-item label="订阅链接 (必须返回合规 Clash YAML，系统将自动读取识别文件名)">
              <el-input v-model="newProfileUrl" placeholder="https://..." clearable />
            </el-form-item>
            <div style="margin-top: 14px;">
              <button class="xui-primary-btn" :disabled="downloadingProfile || !newProfileUrl.trim()" @click="handleDownloadProfile">
                {{ downloadingProfile ? '下载识别中...' : '下载并保存为母本' }}
              </button>
            </div>
          </el-form>
        </el-tab-pane>

        <el-tab-pane label="上传本地 YAML" name="upload">
          <el-upload
            class="upload-3x-panel"
            drag
            action="#"
            :auto-upload="false"
            :on-change="handleFileChange"
            :limit="1"
            accept=".yaml,.yml"
          >
            <el-icon :size="36" color="#8b949e"><UploadFilled /></el-icon>
            <div class="el-upload__text">拖拽母本 YAML 到此处，或 <em>点击上传</em></div>
          </el-upload>
          <div style="margin-top: 14px;">
            <button class="xui-primary-btn" :disabled="!uploadedFile || uploadingProfile" @click="handleUploadProfile">
              {{ uploadingProfile ? '上传处理中...' : '确认上传为母本' }}
            </button>
          </div>
        </el-tab-pane>

        <el-tab-pane label="基于模板新建" name="template">
          <p class="muted-text" style="margin-bottom: 12px;">
            基于项目根目录【母本模板.yml】模板，复制生成一份新的母本配置：
          </p>
          <div style="display: flex; gap: 10px;">
            <el-input v-model="templateProfileName" placeholder="新母本名称，如 自定义分流" style="width: 260px;" />
            <button class="xui-primary-btn" @click="handleCreateDefaultTemplate">立即创建</button>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-dialog>

    <!-- 常用源管理弹窗 (完全 3X-UI 暗黑定制) -->
    <el-dialog
      v-model="sourceModalVisible"
      title="常用订阅源管理"
      width="960px"
      class="xui-custom-dialog"
    >
      <div style="margin-bottom: 14px; display: flex; justify-content: flex-end;">
        <button class="xui-primary-btn" @click="openAddSourceDialog">
          <el-icon><Plus /></el-icon>
          <span>添加新订阅源</span>
        </button>
      </div>
      <!-- 桌面端表格 -->
      <el-table :data="savedSources" style="width: 100%" class="xui-custom-table desktop-only-table" stripe>
        <el-table-column prop="name" label="名称" width="160" />
        <el-table-column prop="url" label="订阅链接" min-width="480" show-overflow-tooltip />
        <el-table-column prop="notes" label="备注" width="110" show-overflow-tooltip />
        <el-table-column label="操作" width="130" align="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" link @click="openEditSourceDialog(row)">编辑</el-button>
            <el-popconfirm title="确定删除此源？" @confirm="handleDeleteSource(row.id)">
              <template #reference>
                <el-button size="small" type="danger" link>删除</el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>

      <!-- 手机端卡片列表 -->
      <div class="mobile-only-cards source-mobile-card-list">
        <div v-for="row in savedSources" :key="row.id" class="source-m-item">
          <div class="smi-head">
            <span class="smi-name">{{ row.name }}</span>
            <span v-if="row.notes" class="smi-notes">{{ row.notes }}</span>
          </div>
          <div class="smi-url">{{ row.url }}</div>
          <div class="smi-actions">
            <button class="pmi-btn" @click="openEditSourceDialog(row)">
              <el-icon><Edit /></el-icon>
              <span>编辑</span>
            </button>
            <el-popconfirm title="确定删除此源？" @confirm="handleDeleteSource(row.id)">
              <template #reference>
                <button class="pmi-btn pmi-btn-danger">
                  <el-icon><Delete /></el-icon>
                  <span>删除</span>
                </button>
              </template>
            </el-popconfirm>
          </div>
        </div>
      </div>
    </el-dialog>

    <!-- 添加 / 编辑常用源弹窗 -->
    <el-dialog
      v-model="addSourceDialogVisible"
      :title="editingSourceId ? '编辑常用订阅源' : '添加常用订阅源'"
      width="480px"
      class="xui-custom-dialog"
    >
      <el-form label-position="top">
        <el-form-item label="订阅源名称 (如: 主力机场)">
          <el-input v-model="sourceForm.name" placeholder="请输入名称" />
        </el-form-item>
        <el-form-item label="订阅链接">
          <el-input v-model="sourceForm.url" placeholder="https://..." />
        </el-form-item>
        <el-form-item label="备注说明 (可选)">
          <el-input v-model="sourceForm.notes" placeholder="选填" />
        </el-form-item>
      </el-form>
      <template #footer>
        <button class="xui-std-btn" @click="addSourceDialogVisible = false">取消</button>
        <button class="xui-primary-btn" style="margin-left: 8px;" @click="handleSaveSource">
          {{ editingSourceId ? '保存修改' : '保存' }}
        </button>
      </template>
    </el-dialog>

    <!-- 母本可视化编辑与源码编辑弹窗 (完全 3X-UI 暗黑科技定制) -->
    <el-dialog
      v-model="profileEditorVisible"
      :fullscreen="isEditorFullscreen"
      width="1280px"
      top="2.5vh"
      class="xui-custom-dialog xui-editor-dialog"
      :class="{ 'is-dialog-fullscreen': isEditorFullscreen }"
      :destroy-on-close="true"
    >
      <template #header="{ close, titleId, titleClass }">
        <div class="xui-dialog-custom-header">
          <span :id="titleId" class="custom-dialog-title">母本编辑: {{ editorProfileName }}</span>
          <div class="custom-dialog-header-actions">
            <!-- 弹窗全屏切换按钮 -->
            <button
              type="button"
              class="dialog-fullscreen-btn"
              :class="{ active: isEditorFullscreen }"
              :title="isEditorFullscreen ? '还原窗口' : '全屏显示'"
              @click="isEditorFullscreen = !isEditorFullscreen"
            >
              <el-icon :size="14">
                <FullScreen v-if="!isEditorFullscreen" />
                <Aim v-else />
              </el-icon>
              <span>{{ isEditorFullscreen ? '还原' : '全屏' }}</span>
            </button>
          </div>
        </div>
      </template>
      <div v-loading="loadingEditorData" class="editor-main-container">
        <!-- 顶部主标签栏 (大间距、清晰层级) -->
        <div class="editor-tabs-bar">
          <div class="editor-segmented-tabs">
            <button
              class="editor-tab-btn"
              :class="{ active: editorActiveTab === 'groups' }"
              @click="switchEditorTab('groups')"
            >
              <el-icon><Files /></el-icon>
              <span>策略组管理</span>
              <span class="tab-count-badge">{{ editorGroups.length }}</span>
            </button>
            <button
              class="editor-tab-btn"
              :class="{ active: editorActiveTab === 'proxies' }"
              @click="switchEditorTab('proxies')"
            >
              <el-icon><Connection /></el-icon>
              <span>节点列表</span>
              <span class="tab-count-badge">{{ editorProxies.length }}</span>
            </button>
            <button
              class="editor-tab-btn"
              :class="{ active: editorActiveTab === 'yaml' }"
              @click="switchEditorTab('yaml')"
            >
              <el-icon><DocumentCopy /></el-icon>
              <span>YAML 源码</span>
            </button>
          </div>

          <div class="editor-meta-pill-group">
            <span v-if="editorRulesCount > 0" class="editor-meta-pill">
              <el-icon style="margin-right: 4px;"><DocumentCopy /></el-icon>
              {{ editorRulesCount }} 条分流规则
            </span>
          </div>
        </div>

        <!-- 1. 策略组管理 (Zashboard 双列卡片网格布局，支持拖拽排序与增删节点) -->
        <div v-if="editorActiveTab === 'groups'" class="editor-tab-content-pane">
          <!-- 策略组工具栏 -->
          <div class="editor-toolbar-row">
            <div class="editor-toolbar-left">
              <el-input
                v-model="groupSearchQuery"
                placeholder="搜索策略组名称或类型..."
                size="small"
                style="width: 320px;"
                clearable
              >
                <template #prefix><el-icon><Search /></el-icon></template>
              </el-input>
              <span class="tb-count-text">共 {{ filteredEditorGroups.length }} / {{ editorGroups.length }} 个策略组</span>
            </div>
            <div class="editor-toolbar-right">
              <button class="xui-primary-btn btn-sm" @click="openAddGroupDialog">
                <el-icon><Plus /></el-icon>
                <span>新建策略组</span>
              </button>
            </div>
          </div>

          <!-- Zashboard 风格 2 列策略组卡片网格 (支持拖拽滚动条自动滚动 & 鼠标滚轮滚动) -->
          <div
            ref="groupsGridRef"
            class="zashboard-groups-grid"
            @dragover="handleGroupsGridDragOver"
            @drop="handleGroupsGridDrop"
            @wheel="handleDragWheel"
          >
            <div
              v-for="(grp, gIdx) in filteredEditorGroups"
              :key="grp.name + '_' + gIdx"
              :data-group-index="gIdx"
              class="z-group-card"
              :class="{
                'is-card-dragging': dragGroupCardIdx === gIdx,
                'is-card-drop-target': dropTargetGroupCardIdx === gIdx
              }"
              draggable="true"
              @dragstart="handleGroupCardDragStart($event, gIdx)"
              @dragover="handleGroupCardDragOver($event, gIdx)"
              @dragleave="handleGroupCardDragLeave"
              @drop.stop="handleGroupCardDrop($event, gIdx)"
              @dragend="handleGroupCardDragEnd"
              @wheel="handleDragWheel"
            >
              <!-- 策略组卡片顶部 -->
              <div class="z-card-header">
                <div class="z-header-left">
                  <span class="z-card-drag-handle" title="按住拖拽调整策略组卡片顺序">⠿</span>
                  <span class="z-group-name" :title="grp.name">{{ grp.name }}</span>
                  <span class="z-type-pill" :class="'type-' + (grp.type || 'select')">{{ grp.type || 'select' }}</span>
                  <span class="z-node-count-badge">{{ (grp.proxies || []).length }} 节点</span>
                </div>
                <div class="z-header-actions">
                  <button class="z-action-btn primary" title="添加节点至此组" @click="openAddNodesToGroup(grp)">
                    <el-icon><Plus /></el-icon>
                    <span>添加节点</span>
                  </button>
                  <button class="z-action-btn" title="编辑策略组参数" @click="openEditGroupModal(grp)">
                    <el-icon><Edit /></el-icon>
                  </button>
                  <el-popconfirm
                    :title="`确定删除策略组「${grp.name}」？`"
                    @confirm="handleDeleteGroup(grp.name)"
                  >
                    <template #reference>
                      <button class="z-action-btn danger" title="删除策略组">
                        <el-icon><Delete /></el-icon>
                      </button>
                    </template>
                  </el-popconfirm>
                </div>
              </div>

              <!-- 自动测速/故障转移参数栏 -->
              <div v-if="grp.type !== 'select'" class="z-card-submeta">
                <span class="z-meta-item" :title="grp.url || '默认测速URL'">
                  <el-icon><Connection /></el-icon> {{ grp.url || '默认测速URL' }}
                </span>
                <span class="z-meta-item">
                  {{ grp.interval || 300 }}s / 容差 {{ grp.tolerance || 50 }}ms
                </span>
              </div>

              <!-- 组内节点卡片 (拖拽排序 + 删除 + 快速添加) -->
              <div
                class="z-card-chips-container"
                @dragover.prevent
                @drop="handleGroupContainerDrop($event, grp, gIdx)"
              >
                <div
                  v-for="(pName, pIdx) in grp.proxies"
                  :key="pName + '_' + pIdx"
                  class="z-node-chip"
                  :class="{
                    'is-dragging': dragGroupIndex === gIdx && dragNodeIndex === pIdx,
                    'is-drop-target': dragGroupIndex === gIdx && dropTargetNodeIndex === pIdx
                  }"
                  draggable="true"
                  @dragstart="handleGroupNodeDragStart($event, gIdx, pIdx)"
                  @dragover.prevent="handleGroupNodeDragOver($event, gIdx, pIdx)"
                  @dragleave="handleGroupNodeDragLeave($event)"
                  @drop.stop="handleGroupNodeDrop($event, gIdx, pIdx)"
                  @dragend="handleGroupNodeDragEnd"
                >
                  <span class="z-drag-handle" title="按住拖拽调整顺序">⠿</span>
                  <span class="z-proto-tag" :class="'proto-' + getMemberType(pName)">
                    {{ getMemberType(pName) }}
                  </span>
                  <span class="z-chip-name" :title="pName">{{ pName }}</span>
                  <button
                    class="z-chip-del-btn"
                    title="从本组移出"
                    @click.stop="removeNodeFromGroup(grp, pIdx)"
                  >
                    ×
                  </button>
                </div>

                <!-- 组内尾部「+ 添加节点」虚线按钮 -->
                <button class="z-add-chip-btn" @click="openAddNodesToGroup(grp)">
                  <el-icon><Plus /></el-icon>
                  <span>添加节点</span>
                </button>

                <div v-if="!grp.proxies || grp.proxies.length === 0" class="z-empty-group-tip">
                  当前策略组暂无节点，点击上方「添加节点」加入
                </div>
              </div>
            </div>
            <div v-if="filteredEditorGroups.length === 0" class="editor-empty-tip">
              未找到匹配的策略组
            </div>
          </div>
        </div>

        <!-- 2. 节点列表 (卡片形式展示) -->
        <div v-else-if="editorActiveTab === 'proxies'" class="editor-tab-content-pane">
          <!-- 节点工具栏 -->
          <div class="editor-toolbar-row">
            <div class="editor-toolbar-left">
              <el-input
                v-model="proxySearchQuery"
                placeholder="搜索节点名称、类型、服务器或端口..."
                size="small"
                style="width: 320px;"
                clearable
              >
                <template #prefix><el-icon><Search /></el-icon></template>
              </el-input>
              <span class="tb-count-text">
                共 {{ filteredEditorProxies.length }} / {{ currentTabProxies.length }} 个节点
                <span v-if="selectedEditorNodeNames.length > 0" class="selected-count-pill">
                  (已选 {{ selectedEditorNodeNames.length }} 个)
                </span>
              </span>
              <button
                v-if="selectedEditorNodeNames.length > 0"
                type="button"
                class="tb-fast-link"
                @click="deselectAllEditorProxies"
              >
                取消选择
              </button>
              <button
                v-else-if="filteredEditorProxies.length > 0"
                type="button"
                class="tb-fast-link"
                @click="selectAllFilteredEditorProxies"
              >
                全选
              </button>
            </div>
            <div class="editor-toolbar-right">
              <button class="xui-std-btn btn-sm" :disabled="testingProfileDelays" @click="handleTestAllProfileNodesDelay">
                <el-icon v-if="!testingProfileDelays"><Odometer /></el-icon>
                <el-icon v-else class="is-loading"><Loading /></el-icon>
                <span>{{ testingProfileDelays ? '真延迟测定中...' : '真延迟测试' }}</span>
              </button>
              <!-- 未选中节点时显示【添加节点】，单选/全选后改为【编辑】按钮 -->
              <button
                v-if="selectedEditorNodeNames.length === 0"
                class="xui-primary-btn btn-sm"
                @click="openAddNodeModal"
              >
                <el-icon><Plus /></el-icon>
                <span>添加节点</span>
              </button>
              <button
                v-else
                class="xui-primary-btn btn-sm active-edit-btn"
                @click="openEditSelectedNodesModal"
              >
                <el-icon><Edit /></el-icon>
                <span>编辑 ({{ selectedEditorNodeNames.length }})</span>
              </button>

              <!-- 未选中任何节点时：显示【清空所有节点】或【清空当前页签节点】 -->
              <el-popconfirm
                v-if="selectedEditorNodeNames.length === 0"
                :title="activeProxySourceTab === 'ALL' ? '确定清空母本中所有节点吗？（不可撤销）' : `确定清空【${activeProxySourceTab}】下的所有节点吗？（共 ${currentTabProxies.length} 个节点，不可撤销）`"
                @confirm="handleClearCurrentTabProxies"
              >
                <template #reference>
                  <button class="xui-std-btn btn-sm danger-btn">
                    {{ activeProxySourceTab === 'ALL' ? '清空所有节点' : '清空当前页签节点' }}
                  </button>
                </template>
              </el-popconfirm>

              <!-- 多选/单选节点后：【清空所有节点】变为【删除选中节点】 -->
              <el-popconfirm
                v-else
                :title="`确定删除选中的 ${selectedEditorNodeNames.length} 个节点吗？将同步从策略组中移除`"
                @confirm="handleDeleteSelectedProxies"
              >
                <template #reference>
                  <button class="xui-std-btn btn-sm danger-btn active-delete-btn">
                    <el-icon style="margin-right: 4px;"><Delete /></el-icon>
                    <span>删除选中节点 ({{ selectedEditorNodeNames.length }})</span>
                  </button>
                </template>
              </el-popconfirm>
            </div>
          </div>

          <!-- 订阅源筛选页签 (第一项固定为【全部】，后续项根据节点所属订阅源自动生成) + 实测真实落地 / 修正并归类 -->
          <div class="editor-source-tabs-bar">
            <button
              v-for="tab in availableProxySourceTabs"
              :key="tab.value"
              type="button"
              class="source-pill-tab"
              :class="{
                active: activeProxySourceTab === tab.value,
                'mismatch-tab': tab.isMismatchTab
              }"
              :title="tab.isMismatchTab ? '筛选节点名称标注国家与实测落地出口国家不一致的节点' : `${tab.label} (${tab.count})`"
              @click="activeProxySourceTab = tab.value"
            >
              <span v-if="tab.isMismatchTab" style="margin-right: 4px;">⚠️</span>
              <span>{{ tab.label }}</span>
              <span class="source-pill-badge">{{ tab.count }}</span>
            </button>

            <button
              v-if="activeProxySourceTab === '__MISMATCH__'"
              type="button"
              class="source-pill-tab country-fix-btn"
              title="将当前「名实不符」页签下所有节点的名称与国旗修正为实测落地国家，末尾追加 -T 并同步更新所有策略组引用"
              @click="handleFixEditorMismatchNodes"
            >
              <el-icon :size="13" style="margin-right: 5px;"><Edit /></el-icon>
              <span>修正并归类 ({{ currentTabProxies.length }})</span>
            </button>
            <button
              v-else-if="editorProxies.length > 0"
              type="button"
              class="source-pill-tab country-probe-btn"
              :disabled="probingEditorCountries"
              :title="selectedEditorNodeNames.length > 0 ? `经由 Mihomo 实测已勾选的 ${selectedEditorNodeNames.length} 个节点的真实出口落地国家` : '经由 Mihomo 实测当前页签下所有节点的真实出口落地国家'"
              @click="handleProbeEditorRealCountries"
            >
              <el-icon v-if="probingEditorCountries" class="is-loading" :size="13" style="margin-right: 5px;"><Loading /></el-icon>
              <el-icon v-else :size="13" style="margin-right: 5px;"><Location /></el-icon>
              <span>{{ probingEditorCountries ? '实测落地中...' : (selectedEditorNodeNames.length > 0 ? `实测已选落地 (${selectedEditorNodeNames.length})` : '实测真实落地') }}</span>
            </button>
          </div>

          <!-- 节点卡片网格 (支持多选/单选，边框 #2159d3 描边) -->
          <div class="proxies-cards-grid">
            <div
              v-for="(node, nIdx) in filteredEditorProxies"
              :key="node.name + '_' + nIdx"
              class="editor-node-card"
              :class="{ 'is-selected': isEditorNodeSelected(node.name) }"
              @click="toggleEditorNodeSelection(node.name)"
            >
              <div class="n-card-top">
                <span class="node-protocol-tag" :class="'proto-' + (node.type || 'unknown')">
                  {{ node.ports ? (node['hop-interval'] ? `${node.type} (跳跃 ${node['hop-interval']}s)` : `${node.type} (跳跃)`) : (node.type || 'custom') }}
                </span>
                <div class="n-card-actions" @click.stop>
                  <button class="n-icon-btn edit" title="编辑节点" @click.stop="openEditNodeDetail(node)">
                    <el-icon><Edit /></el-icon>
                  </button>
                  <el-popconfirm
                    title="确定删除此节点？将同步从已加入的策略组中移除"
                    @confirm="handleDeleteProxy(node.name)"
                  >
                    <template #reference>
                      <button class="n-icon-btn delete" title="删除节点" @click.stop>
                        <el-icon><Delete /></el-icon>
                      </button>
                    </template>
                  </el-popconfirm>
                </div>
              </div>

              <el-tooltip :content="node.name" placement="top" :show-after="300" :enterable="false">
                <div class="n-card-title">
                  {{ node.name }}
                </div>
              </el-tooltip>

              <div class="n-card-server">
                <el-icon class="server-icon"><Connection /></el-icon>
                <span class="server-text" :title="(node.server || '-') + ':' + (node.ports || node.port || '-')">
                  {{ node.server || '-' }}:{{ node.ports || node.port || '-' }}
                </span>
              </div>

              <!-- 节点国家/区域 (在 IP/域名下一行显示) -->
              <div class="n-card-location">
                <el-icon class="loc-icon"><Location /></el-icon>
                <span
                  v-if="getNodeLocation(node, ipLocationMap).svg"
                  class="country-flag-svg"
                  v-html="getNodeLocation(node, ipLocationMap).svg"
                ></span>
                <span v-else class="loc-flag">{{ getNodeLocation(node, ipLocationMap).flag }}</span>
                <span class="loc-text" :title="getNodeLocation(node, ipLocationMap).fullText">
                  {{ getNodeLocation(node, ipLocationMap).text }}
                </span>
                <span
                  v-if="getNodeLocation(node, ipLocationMap).mismatch"
                  class="node-mismatch-pill"
                  style="margin-left: auto; margin-right: 0;"
                  :title="getNodeLocation(node, ipLocationMap).fullText"
                >
                  实测: {{ getNodeLocation(node, ipLocationMap).text }}
                </span>
                <span
                  v-else-if="node.probe_failed"
                  class="node-probe-failed-pill"
                  style="margin-left: auto; margin-right: 0;"
                  title="该节点在实测落地国家时超时或未响应，当前仍按节点名称归类"
                >
                  未测出
                </span>
              </div>

              <div class="n-card-footer">
                <el-tooltip placement="top" :content="`点击增减所属策略组 (当前: ${getNodeGroupsTooltip(node.name)})`">
                  <span class="groups-included-pill clickable" @click.stop="openNodeGroupsModal(node)">
                    <el-icon style="margin-right: 4px;"><Files /></el-icon>
                    所属 {{ getNodeGroupsCount(node.name) }} 个策略组
                  </span>
                </el-tooltip>

                <span
                  class="node-delay-pill"
                  :class="node.delay === 0 ? 'delay-testing' : (node.delay !== undefined ? getDelayClass(node.delay) : 'delay-none')"
                  :title="node.delay > 0 ? `${node.delay} ms (Mihomo Unified Delay 真实延迟，点击重测)` : '点击单节点测真实延迟'"
                  @click.stop="handleTestSingleProfileNodeDelay(node)"
                >
                  <el-icon v-if="node.delay === 0" class="is-loading" style="margin-right: 2px;"><Loading /></el-icon>
                  {{ node.delay === 0 ? '测速中' : (node.delay > 0 ? `${node.delay} ms` : (node.delay === -1 ? '超时' : '测延迟')) }}
                </span>
              </div>
            </div>

            <div v-if="filteredEditorProxies.length === 0" class="editor-empty-tip">
              未找到匹配的代理节点
            </div>
          </div>
        </div>

        <!-- 3. YAML 源码面板 (已升级为专业代码编辑器：语法高亮、行号、折叠、智能缩进) -->
        <div v-else class="editor-yaml-layout">
          <div class="yaml-toolbar-tip">
            <span>支持在线直接编辑 YAML 源码。在可视化界面与源码之间切换时，系统会自动双向同步与校验。</span>
          </div>
          <YamlCodeEditor
            v-model="rawYamlContent"
            :profile-name="editorProfileName"
            height="560px"
            placeholder="正在加载 YAML 源码..."
          />
        </div>
      </div>

      <template #footer>
        <div class="editor-footer-flex">
          <div class="footer-callout">
            <span class="f-tip">修改后点击「保存更改」，系统将自动生成快照备份并更新母本文件。</span>
          </div>
          <div class="footer-btns">
            <button class="xui-std-btn" @click="profileEditorVisible = false">关闭</button>
            <button
              class="xui-primary-btn"
              style="margin-left: 10px;"
              :disabled="savingEditor"
              @click="handleSaveEditorData"
            >
              <el-icon v-if="savingEditor" class="is-loading"><Loading /></el-icon>
              <span>{{ savingEditor ? '保存中...' : '保存更改' }}</span>
            </button>
          </div>
        </div>
      </template>
    </el-dialog>

    <!-- 新建策略组弹窗 -->
    <el-dialog
      v-model="addGroupDialogVisible"
      title="新建策略组"
      width="540px"
      class="xui-custom-dialog"
    >
      <el-form label-position="top">
        <el-form-item label="策略组名称">
          <el-input v-model="newGroupForm.name" placeholder="例如: 港澳台节点" />
        </el-form-item>
        <el-form-item label="策略类型">
          <el-select v-model="newGroupForm.type" style="width: 100%;">
            <el-option label="select (手动选择)" value="select" />
            <el-option label="url-test (自动测速)" value="url-test" />
            <el-option label="fallback (故障转移)" value="fallback" />
            <el-option label="load-balance (负载均衡)" value="load-balance" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="newGroupForm.type !== 'select'" label="测速接口 URL">
          <el-input v-model="newGroupForm.url" placeholder="http://cp.cloudflare.com/generate_204" />
        </el-form-item>

        <!-- 关联域名规则 -->
        <div class="group-rules-section">
          <div class="rules-section-header">
            <span class="rules-section-title">分流域名规则 (选填)</span>
            <span class="rules-section-tip">新建策略组时同步添加域名规则（分流到此策略组）</span>
          </div>

          <div v-if="newGroupRules.length > 0" class="rules-list-container">
            <div v-for="(r, rIdx) in newGroupRules" :key="rIdx" class="rule-item-chip">
              <span class="rule-type-badge">{{ r.type }}</span>
              <span class="rule-payload-text" :title="r.payload">{{ r.payload }}</span>
              <button type="button" class="rule-del-btn" title="删除" @click.stop="removeNewGroupRule(rIdx)">×</button>
            </div>
          </div>
          <div v-else class="rules-empty-note">
            暂未添加域名规则（支持创建后随时在策略组中增删）
          </div>

          <div class="rule-add-bar">
            <el-select v-model="newGroupRuleType" size="small" style="width: 150px;">
              <el-option label="DOMAIN-SUFFIX" value="DOMAIN-SUFFIX" />
              <el-option label="DOMAIN" value="DOMAIN" />
              <el-option label="DOMAIN-KEYWORD" value="DOMAIN-KEYWORD" />
              <el-option label="GEOSITE" value="GEOSITE" />
            </el-select>
            <el-input
              v-model="newGroupRulePayload"
              size="small"
              placeholder="输入域名，如 openai.com"
              style="flex: 1;"
              @keyup.enter="addNewGroupRule"
            />
            <button type="button" class="xui-std-btn btn-xs" @click="addNewGroupRule">
              <el-icon><Plus /></el-icon>
              <span>添加规则</span>
            </button>
          </div>
        </div>
      </el-form>
      <template #footer>
        <button class="xui-std-btn" @click="addGroupDialogVisible = false">取消</button>
        <button class="xui-primary-btn" style="margin-left: 8px;" @click="confirmAddNewGroup">创建策略组</button>
      </template>
    </el-dialog>

    <!-- 添加 / 编辑节点弹窗 -->
    <el-dialog
      v-model="editNodeModalVisible"
      :title="isEditingExistingNode ? '编辑节点参数' : '添加节点至母本'"
      width="580px"
      class="xui-custom-dialog"
    >
      <div v-if="!isEditingExistingNode" class="node-import-mode-tabs" style="margin-bottom: 14px;">
        <div class="protocol-tabs-group">
          <button class="p-tab-btn" :class="{ active: nodeAddMode === 'link' }" @click="nodeAddMode = 'link'">粘贴分享链接导入</button>
          <button class="p-tab-btn" :class="{ active: nodeAddMode === 'form' }" @click="nodeAddMode = 'form'">手动表单填写</button>
        </div>
      </div>

      <div v-if="!isEditingExistingNode && nodeAddMode === 'link'">
        <el-form label-position="top">
          <el-form-item label="节点分享链接 (支持 vless / vmess / ss / hysteria2 / trojan 等)">
            <el-input
              v-model="nodeLinkInput"
              type="textarea"
              :rows="4"
              placeholder="例如: hysteria2://password@1.2.3.4:443?sni=example.com#香港节点"
            />
          </el-form-item>
        </el-form>
      </div>

      <div v-else>
        <el-form label-position="top">
          <div class="form-cols-2">
            <el-form-item label="节点名称">
              <el-input v-model="currentNodeForm.name" placeholder="请输入节点名称" />
            </el-form-item>
            <el-form-item label="协议类型">
              <el-select v-model="currentNodeForm.type" style="width: 100%;">
                <el-option label="hysteria2" value="hysteria2" />
                <el-option label="vless" value="vless" />
                <el-option label="vmess" value="vmess" />
                <el-option label="shadowsocks (ss)" value="ss" />
                <el-option label="trojan" value="trojan" />
              </el-select>
            </el-form-item>
          </div>
          <div class="form-cols-2">
            <el-form-item label="服务器地址 (IP / 域名)">
              <el-input v-model="currentNodeForm.server" placeholder="例如: 1.2.3.4" />
            </el-form-item>
            <el-form-item label="端口">
              <el-input v-model="currentNodeForm.port" placeholder="例如: 443 或 20000-40000 (端口跳跃)" />
            </el-form-item>
          </div>
          <!-- 端口跳跃节点：跳跃间隔 (hop-interval) 设置项 -->
          <el-form-item v-if="isPortHopNode" label="端口跳跃间隔 (hop-interval，单位为秒)">
            <el-input
              v-model="currentNodeForm['hop-interval']"
              type="number"
              min="1"
            />
          </el-form-item>
          <div class="form-cols-2">
            <el-form-item label="所属订阅源">
              <el-input v-model="currentNodeForm.sub_source" placeholder="例如: 飞鸟云 / 自建节点" />
            </el-form-item>
            <el-form-item label="密码 / UUID / 密钥">
              <el-input v-model="currentNodeForm.password" placeholder="密码或 UUID" />
            </el-form-item>
          </div>
          <div class="form-cols-2">
            <el-form-item label="SNI / ServerName (选填)">
              <el-input v-model="currentNodeForm.sni" placeholder="例如: example.com" />
            </el-form-item>
            <el-form-item label="跳过证书校验 (skip-cert-verify)">
              <el-switch v-model="currentNodeForm['skip-cert-verify']" />
            </el-form-item>
          </div>
        </el-form>
      </div>

      <!-- 要添加到的策略组 (粘贴链接导入与手动填写均支持) -->
      <div class="target-groups-select-section">
        <div class="tg-section-header">
          <span class="tg-section-title">
            要添加到的策略组
            <span class="tg-count-badge">{{ newNodeTargetGroupNames.length }} / {{ editorGroups.length }}</span>
          </span>
          <div class="tg-quick-actions">
            <button type="button" class="tg-link-btn" @click="newNodeTargetGroupNames = editorGroups.map(g => g.name)">全选</button>
            <button type="button" class="tg-link-btn" @click="newNodeTargetGroupNames = []">清空</button>
          </div>
        </div>
        <div class="tg-checkbox-scroll">
          <el-checkbox-group v-model="newNodeTargetGroupNames">
            <div class="tg-checkbox-grid">
              <el-checkbox
                v-for="grp in editorGroups"
                :key="grp.name"
                :label="grp.name"
                :value="grp.name"
              >
                <span class="tg-cb-label" :title="grp.name">{{ grp.name }}</span>
              </el-checkbox>
            </div>
          </el-checkbox-group>
          <div v-if="editorGroups.length === 0" class="tg-empty-tip">
            母本中暂无策略组
          </div>
        </div>
      </div>

      <template #footer>
        <button class="xui-std-btn" @click="editNodeModalVisible = false">取消</button>
        <button class="xui-primary-btn" style="margin-left: 8px;" @click="confirmSaveNode">
          {{ isEditingExistingNode ? '保存修改' : '确认添加' }}
        </button>
      </template>
    </el-dialog>

    <!-- 管理单节点所属策略组弹窗 (点击卡片所属策略组时唤起) -->
    <el-dialog
      v-model="nodeGroupsModalVisible"
      :title="`管理节点所属策略组: ${currentNodeForGroups?.name || ''}`"
      width="560px"
      class="xui-custom-dialog node-groups-dialog"
    >
      <div v-if="currentNodeForGroups" class="node-groups-modal-inner">
        <!-- 节点基本信息横幅 -->
        <div class="node-meta-banner">
          <div class="nmb-type-badge">{{ currentNodeForGroups.type?.toUpperCase() }}</div>
          <div class="nmb-info">
            <div class="nmb-name">{{ currentNodeForGroups.name }}</div>
            <div class="nmb-server">{{ currentNodeForGroups.server }}:{{ currentNodeForGroups.port || currentNodeForGroups.ports }}</div>
          </div>
        </div>

        <!-- 搜索与快捷操作栏 -->
        <div class="ng-action-bar">
          <el-input
            v-model="nodeGroupsSearchQuery"
            placeholder="搜索策略组名称或类型..."
            clearable
            size="small"
            style="flex: 1;"
          >
            <template #prefix><el-icon><Search /></el-icon></template>
          </el-input>
          <div class="ng-quick-btns">
            <button type="button" class="ng-btn-text" @click="selectAllGroupsForNode">全选</button>
            <button type="button" class="ng-btn-text" @click="selectedGroupNamesForNode = []">清空</button>
            <button type="button" class="ng-btn-text" @click="invertGroupsForNode">反选</button>
          </div>
        </div>

        <!-- 策略组勾选列表 -->
        <div class="ng-list-scroll">
          <div
            v-for="grp in filteredGroupsForNodeModal"
            :key="grp.name"
            class="ng-group-row"
            @click="toggleGroupForNode(grp.name)"
          >
            <el-checkbox
              :model-value="selectedGroupNamesForNode.includes(grp.name)"
              @click.stop
              @change="toggleGroupForNode(grp.name)"
            />
            <div class="ng-row-main">
              <span class="ng-row-name">{{ grp.name }}</span>
              <span class="ng-row-type">{{ grp.type }}</span>
            </div>
            <div class="ng-row-meta">
              共 {{ (grp.proxies || []).length }} 个节点
            </div>
          </div>

          <div v-if="filteredGroupsForNodeModal.length === 0" class="ng-empty-tip">
            未找到匹配的策略组
          </div>
        </div>

        <div class="ng-footer-summary">
          当前已选中 <strong>{{ selectedGroupNamesForNode.length }}</strong> / {{ editorGroups.length }} 个策略组
        </div>
      </div>

      <template #footer>
        <button class="xui-std-btn" @click="nodeGroupsModalVisible = false">取消</button>
        <button class="xui-primary-btn" style="margin-left: 8px;" @click="confirmSaveNodeGroups">
          保存策略组配置
        </button>
      </template>
    </el-dialog>

    <!-- 选中节点批量/单选编辑弹窗（编辑所属订阅源 / 要添加的策略组） -->
    <el-dialog
      v-model="editSelectedNodesModalVisible"
      :title="selectedEditorNodeNames.length === 1 ? `编辑节点: ${selectedEditorNodeNames[0]}` : `批量编辑节点 (已选 ${selectedEditorNodeNames.length} 个)`"
      width="620px"
      class="xui-custom-dialog batch-edit-dialog"
    >
      <div class="batch-edit-modal-inner">
        <!-- 顶部信息栏 -->
        <div class="be-node-preview">
          <div class="be-preview-header">
            <span class="be-preview-title">
              {{ selectedEditorNodeNames.length === 1 ? '当前选中的节点' : `已选中的 ${selectedEditorNodeNames.length} 个节点` }}
            </span>
            <span class="be-preview-count">共 {{ selectedEditorNodeNames.length }} 个节点</span>
          </div>
          <div class="be-tags-scroll">
            <span v-for="name in selectedEditorNodeNames.slice(0, 10)" :key="name" class="be-node-tag">
              {{ name }}
            </span>
            <span v-if="selectedEditorNodeNames.length > 10" class="be-more-tag">
              + 还有 {{ selectedEditorNodeNames.length - 10 }} 个节点...
            </span>
          </div>
        </div>

        <!-- 1. 所属订阅源设置 -->
        <div class="be-section">
          <div class="be-section-label">
            <span class="be-label-text">所属订阅源</span>
            <span v-if="selectedEditorNodeNames.length > 1 && !editNodesForm.sub_source" class="be-label-tip">
              (留空或不修改则保持各节点原有订阅源不变)
            </span>
          </div>
          <el-select
            v-model="editNodesForm.sub_source"
            filterable
            allow-create
            default-first-option
            clearable
            placeholder="请选择现有订阅源或直接输入新源名称..."
            style="width: 100%;"
          >
            <el-option
              v-for="src in allExistingSourceNames"
              :key="src"
              :label="src"
              :value="src"
            />
          </el-select>
        </div>

        <!-- 2. 要添加的策略组设置 -->
        <div class="be-section">
          <div class="be-section-label-row">
            <span class="be-label-text">要添加的策略组</span>
            <!-- 多选时提供模式选择 -->
            <div v-if="selectedEditorNodeNames.length > 1" class="be-mode-selector">
              <el-radio-group v-model="editNodesForm.group_mode" size="small">
                <el-radio-button value="add">增量加入</el-radio-button>
                <el-radio-button value="set">覆盖重设</el-radio-button>
                <el-radio-button value="remove">批量移出</el-radio-button>
              </el-radio-group>
            </div>
          </div>

          <div v-if="selectedEditorNodeNames.length > 1" class="be-mode-tip">
            <span v-if="editNodesForm.group_mode === 'add'">
              💡 <strong>增量加入</strong>：将选中的 {{ selectedEditorNodeNames.length }} 个节点加入勾选的策略组，保留各节点原有的其他策略组
            </span>
            <span v-else-if="editNodesForm.group_mode === 'set'">
              ⚠️ <strong>覆盖重设</strong>：将选中节点的所属策略组统一重设为勾选的策略组（未勾选的策略组将被移出）
            </span>
            <span v-else-if="editNodesForm.group_mode === 'remove'">
              ⛔ <strong>批量移出</strong>：将选中的节点从下方勾选的策略组中移出
            </span>
          </div>

          <!-- 搜索与快捷全选/清空/反选 -->
          <div class="ng-action-bar" style="margin-top: 10px;">
            <el-input
              v-model="editNodesForm.search_query"
              placeholder="搜索策略组名称或类型..."
              clearable
              size="small"
              style="flex: 1;"
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <div class="ng-quick-btns">
              <button type="button" class="ng-btn-text" @click="selectAllGroupsForBatchEdit">全选</button>
              <button type="button" class="ng-btn-text" @click="clearAllGroupsForBatchEdit">清空</button>
              <button type="button" class="ng-btn-text" @click="invertGroupsForBatchEdit">反选</button>
            </div>
          </div>

          <!-- 策略组列表滚动框 -->
          <div class="ng-list-scroll" style="max-height: 240px;">
            <div
              v-for="grp in filteredGroupsForBatchEditModal"
              :key="grp.name"
              class="ng-group-row"
              @click="toggleGroupForBatchEdit(grp.name)"
            >
              <el-checkbox
                :model-value="editNodesForm.target_groups.includes(grp.name)"
                @click.stop
                @change="toggleGroupForBatchEdit(grp.name)"
              />
              <div class="ng-row-main">
                <span class="ng-row-name">{{ grp.name }}</span>
                <span class="ng-row-type">{{ grp.type }}</span>
              </div>
              <div class="ng-row-meta">
                共 {{ (grp.proxies || []).length }} 个节点
              </div>
            </div>

            <div v-if="filteredGroupsForBatchEditModal.length === 0" class="ng-empty-tip">
              未找到匹配的策略组
            </div>
          </div>

          <div class="ng-footer-summary">
            当前已勾选 <strong>{{ editNodesForm.target_groups.length }}</strong> / {{ editorGroups.length }} 个策略组
          </div>
        </div>
      </div>

      <template #footer>
        <button class="xui-std-btn" @click="editSelectedNodesModalVisible = false">取消</button>
        <button class="xui-primary-btn" style="margin-left: 8px;" @click="confirmSaveBatchEditNodes">
          保存修改
        </button>
      </template>
    </el-dialog>

    <!-- 编辑策略组参数弹窗 -->
    <el-dialog
      v-model="editGroupModalVisible"
      :title="`编辑策略组: ${editingGroupForm.name}`"
      width="560px"
      class="xui-custom-dialog"
    >
      <el-form label-position="top">
        <el-form-item label="策略组名称">
          <el-input v-model="editingGroupForm.name" placeholder="策略组名称" />
        </el-form-item>
        <el-form-item label="策略类型 (Type)">
          <el-select v-model="editingGroupForm.type" style="width: 100%;">
            <el-option label="select (手动选择)" value="select" />
            <el-option label="url-test (自动测速)" value="url-test" />
            <el-option label="fallback (故障转移)" value="fallback" />
            <el-option label="load-balance (负载均衡)" value="load-balance" />
          </el-select>
        </el-form-item>
        <template v-if="editingGroupForm.type !== 'select'">
          <el-form-item label="测速接口 URL">
            <el-input v-model="editingGroupForm.url" placeholder="http://cp.cloudflare.com/generate_204" />
          </el-form-item>
          <div class="form-cols-2">
            <el-form-item label="测速间隔 (秒)">
              <el-input-number v-model="editingGroupForm.interval" :min="10" :max="86400" style="width: 100%;" />
            </el-form-item>
            <el-form-item label="容差 (ms)">
              <el-input-number v-model="editingGroupForm.tolerance" :min="0" :max="5000" style="width: 100%;" />
            </el-form-item>
          </div>
        </template>

        <!-- 编辑策略组：自动显示该策略组下的所有域名规则，可以增删 -->
        <div class="group-rules-section">
          <div class="rules-section-header">
            <span class="rules-section-title">该策略组下的域名规则 (共 {{ currentGroupRules.length }} 条)</span>
            <span class="rules-section-tip">所有命中此类域名的流量都将被路由到此策略组</span>
          </div>

          <!-- 规则列表 -->
          <div class="rules-list-container">
            <div v-for="r in currentGroupRules" :key="r.index" class="rule-item-chip">
              <span class="rule-type-badge">{{ r.type }}</span>
              <span class="rule-payload-text" :title="r.payload">{{ r.payload }}</span>
              <button type="button" class="rule-del-btn" title="删除此规则" @click.stop="deleteGroupRule(r.index)">×</button>
            </div>
            <div v-if="currentGroupRules.length === 0" class="rules-empty-note">
              此策略组暂无专属分流域名规则
            </div>
          </div>

          <!-- 增补新规则 -->
          <div class="rule-add-bar">
            <el-select v-model="editGroupRuleType" size="small" style="width: 150px;">
              <el-option label="DOMAIN-SUFFIX" value="DOMAIN-SUFFIX" />
              <el-option label="DOMAIN" value="DOMAIN" />
              <el-option label="DOMAIN-KEYWORD" value="DOMAIN-KEYWORD" />
              <el-option label="GEOSITE" value="GEOSITE" />
            </el-select>
            <el-input
              v-model="editGroupRulePayload"
              size="small"
              placeholder="输入域名，如 google.com 或 openai"
              style="flex: 1;"
              @keyup.enter="addRuleToCurrentGroup"
            />
            <button type="button" class="xui-std-btn btn-xs" @click="addRuleToCurrentGroup">
              <el-icon><Plus /></el-icon>
              <span>添加规则</span>
            </button>
          </div>
        </div>
      </el-form>
      <template #footer>
        <button class="xui-std-btn" @click="editGroupModalVisible = false">取消</button>
        <button class="xui-primary-btn" style="margin-left: 8px;" @click="confirmSaveGroupEdit">保存设置</button>
      </template>
    </el-dialog>

    <!-- 向策略组添加节点弹窗 -->
    <el-dialog
      v-model="addNodesModalVisible"
      :title="`向「${targetGroupForAdding?.name || ''}」添加节点`"
      width="700px"
      class="xui-custom-dialog"
    >
      <div class="add-nodes-modal-body">
        <div class="add-nodes-toolbar">
          <el-input
            v-model="addNodesSearchQuery"
            placeholder="搜索待添加节点名称或协议..."
            size="small"
            style="width: 260px;"
            clearable
          >
            <template #prefix><el-icon><Search /></el-icon></template>
          </el-input>
          <div class="quick-pick-btns">
            <button class="xui-std-btn btn-xs" @click="selectAllProxiesToAdd">全选母本节点</button>
            <button class="xui-std-btn btn-xs" @click="selectDirectRejectToAdd">+ 直连/拦截</button>
            <button class="xui-std-btn btn-xs" @click="selectedNodesToAdd = []">清空勾选</button>
          </div>
        </div>

        <div class="add-nodes-scroll-area">
          <!-- 1. 内置出站 -->
          <div class="node-category-section">
            <div class="cat-title">内置出站</div>
            <div class="cat-checkbox-grid">
              <label
                v-for="item in ['DIRECT', 'REJECT']"
                :key="item"
                class="node-select-item"
                :class="{
                  'already-in': isItemInTargetGroup(item),
                  'selected': selectedNodesToAdd.includes(item)
                }"
              >
                <input
                  type="checkbox"
                  :value="item"
                  :disabled="isItemInTargetGroup(item)"
                  v-model="selectedNodesToAdd"
                />
                <span class="z-proto-tag" :class="'proto-' + item.toLowerCase()">{{ item }}</span>
                <span class="select-item-name">{{ item }}</span>
                <span v-if="isItemInTargetGroup(item)" class="already-badge">已在组内</span>
              </label>
            </div>
          </div>

          <!-- 2. 其它策略组 -->
          <div v-if="candidateGroupsList.length > 0" class="node-category-section">
            <div class="cat-title">其它策略组 (嵌套引用)</div>
            <div class="cat-checkbox-grid">
              <label
                v-for="grp in candidateGroupsList"
                :key="grp.name"
                class="node-select-item"
                :class="{
                  'already-in': isItemInTargetGroup(grp.name),
                  'selected': selectedNodesToAdd.includes(grp.name)
                }"
              >
                <input
                  type="checkbox"
                  :value="grp.name"
                  :disabled="isItemInTargetGroup(grp.name)"
                  v-model="selectedNodesToAdd"
                />
                <span class="z-proto-tag proto-group">GROUP</span>
                <span class="select-item-name" :title="grp.name">{{ grp.name }}</span>
                <span v-if="isItemInTargetGroup(grp.name)" class="already-badge">已在组内</span>
              </label>
            </div>
          </div>

          <!-- 3. 母本节点 -->
          <div class="node-category-section">
            <div class="cat-title">母本节点 ({{ filteredCandidatesProxies.length }})</div>
            <div class="cat-checkbox-grid">
              <label
                v-for="p in filteredCandidatesProxies"
                :key="p.name"
                class="node-select-item"
                :class="{
                  'already-in': isItemInTargetGroup(p.name),
                  'selected': selectedNodesToAdd.includes(p.name)
                }"
              >
                <input
                  type="checkbox"
                  :value="p.name"
                  :disabled="isItemInTargetGroup(p.name)"
                  v-model="selectedNodesToAdd"
                />
                <span class="z-proto-tag" :class="'proto-' + (p.type || 'custom')">{{ p.type || 'custom' }}</span>
                <span class="select-item-name" :title="p.name">{{ p.name }}</span>
                <span v-if="isItemInTargetGroup(p.name)" class="already-badge">已在组内</span>
              </label>
            </div>
          </div>
        </div>
      </div>
      <template #footer>
        <button class="xui-std-btn" @click="addNodesModalVisible = false">取消</button>
        <button
          class="xui-primary-btn"
          style="margin-left: 8px;"
          :disabled="selectedNodesToAdd.length === 0"
          @click="confirmAddNodesToGroup"
        >
          确认添加 ({{ selectedNodesToAdd.length }})
        </button>
      </template>
    </el-dialog>

    <!-- 备份列表抽屉 -->
    <el-drawer
      v-model="backupDrawerVisible"
      :title="`[${backupProfileName}] 快照备份记录 (${backupsList.length}/20)`"
      size="440px"
      class="xui-custom-drawer"
    >
      <div style="font-size: 12px; color: #8b949e; margin-bottom: 14px; padding: 0 10px; line-height: 1.5;">系统已开启自动配额保护：每个母本最多保留最新的 20 份快照，超出时将自动轮换清理最旧版本。</div>
      <el-timeline v-if="backupsList.length > 0" style="padding-left: 10px;">
        <el-timeline-item
          v-for="b in backupsList"
          :key="b.filename"
          :timestamp="b.created_at"
          placement="top"
        >
          <div class="backup-box-row">
            <div class="b-details">
              <span class="b-title">{{ b.filename }}</span>
              <span class="b-filesize">{{ (b.size / 1024).toFixed(1) }} KB</span>
            </div>
            <div style="margin-top: 8px; text-align: right; display: flex; justify-content: flex-end; gap: 8px;">
              <el-popconfirm title="确认回退至该快照？" @confirm="handleRestoreBackup(b.filename)">
                <template #reference>
                  <el-button size="small" type="warning" plain>恢复此版本</el-button>
                </template>
              </el-popconfirm>
              <el-popconfirm title="确认永久删除此快照备份？" @confirm="handleDeleteBackup(b.filename)">
                <template #reference>
                  <el-button size="small" type="danger" plain>删除</el-button>
                </template>
              </el-popconfirm>
            </div>
          </div>
        </el-timeline-item>
      </el-timeline>
      <div v-else class="muted-text" style="text-align: center; padding: 40px 0;">暂无快照备份</div>
    </el-drawer>
    <!-- 提取外部节点进度弹窗 (完全 3X-UI 暗黑风格) -->
    <el-dialog
      v-model="fetchProgressVisible"
      title="提取外部节点进度"
      width="560px"
      :close-on-click-modal="false"
      :close-on-press-escape="false"
      :show-close="fetchProgressData.isDone || fetchProgressData.isError"
      class="xui-custom-dialog fetch-progress-dialog"
    >
      <div class="fetch-progress-body">
        <!-- 顶部主状态展示 -->
        <div class="progress-main-status">
          <div class="status-icon-wrap">
            <el-icon v-if="fetchProgressData.isDone" :size="30" style="color: #4ade80;"><CircleCheck /></el-icon>
            <el-icon v-else-if="fetchProgressData.isError" :size="30" style="color: #f87171;"><CircleClose /></el-icon>
            <el-icon v-else class="is-loading" :size="30" style="color: #38bdf8;"><Loading /></el-icon>
          </div>
          <div class="status-texts">
            <div class="status-primary-title">
              {{ fetchProgressData.isDone ? '节点提取与延迟过滤完成' : (fetchProgressData.isError ? '提取失败' : '正在提取外部节点...') }}
            </div>
            <div class="status-sub-msg">
              {{ fetchProgressData.msg || '正在准备连接...' }}
            </div>
          </div>
        </div>

        <!-- 3X-UI 高质感进度条 -->
        <div class="progress-bar-container">
          <div class="progress-track">
            <div
              class="progress-fill"
              :class="{
                'fill-success': fetchProgressData.isDone,
                'fill-error': fetchProgressData.isError,
                'fill-active': !fetchProgressData.isDone && !fetchProgressData.isError
              }"
              :style="{ width: fetchProgressData.percent + '%' }"
            ></div>
          </div>
          <div class="progress-percent-label">{{ fetchProgressData.percent }}%</div>
        </div>

        <!-- 实时数据统计卡片 -->
        <div class="progress-stats-grid">
          <div class="stat-mini-card">
            <span class="stat-num">{{ fetchProgressData.total_raw || 0 }}</span>
            <span class="stat-lbl">原始节点</span>
          </div>
          <div class="stat-mini-card">
            <span class="stat-num text-green">{{ fetchProgressData.alive_count || 0 }}</span>
            <span class="stat-lbl">有效存活</span>
          </div>
          <div class="stat-mini-card">
            <span class="stat-num text-red">{{ fetchProgressData.filtered_count || 0 }}</span>
            <span class="stat-lbl">过滤失效/广告</span>
          </div>
        </div>

        <!-- 流程步骤状态线 -->
        <div class="progress-steps-list">
          <div class="p-step-item" :class="getStepClass(1)">
            <span class="step-indicator">
              <el-icon v-if="fetchProgressData.step > 1" :size="12"><Check /></el-icon>
              <span v-else>1</span>
            </span>
            <span class="step-text">连接订阅源并拉取配置数据</span>
          </div>

          <div class="p-step-item" :class="getStepClass(2)">
            <span class="step-indicator">
              <el-icon v-if="fetchProgressData.step > 2" :size="12"><Check /></el-icon>
              <span v-else>2</span>
            </span>
            <span class="step-text">解析 Vless / Vmess / SS / Hysteria 协议节点</span>
          </div>

          <div class="p-step-item" :class="getStepClass(3)">
            <span class="step-indicator">
              <el-icon v-if="fetchProgressData.step > 3" :size="12"><Check /></el-icon>
              <span v-else>3</span>
            </span>
            <span class="step-text">Mihomo 内核开启 Unified Delay 并发测定真实延迟并过滤死节点</span>
          </div>

          <div class="p-step-item" :class="getStepClass(4)">
            <span class="step-indicator">
              <el-icon v-if="fetchProgressData.step >= 4" :size="12"><Check /></el-icon>
              <span v-else>4</span>
            </span>
            <span class="step-text">卡片池就绪，完成 URL Test 延迟测定</span>
          </div>
        </div>
      </div>

      <template #footer>
        <div class="dialog-footer-actions">
          <button
            v-if="!fetchProgressData.isDone && !fetchProgressData.isError && fetchProgressData.step >= 2"
            class="xui-primary-btn"
            :disabled="skippingFetchTest"
            @click="skipFetchTestProgress"
            title="跳过剩余延迟探测，立即展示已解析的节点列表（之后可点击单卡片按需测速）"
          >
            {{ skippingFetchTest ? '正在跳过...' : '跳过测试' }}
          </button>
          <button
            v-if="!fetchProgressData.isDone && !fetchProgressData.isError"
            class="xui-std-btn"
            @click="cancelFetchProgress"
          >
            取消提取
          </button>
          <button
            v-if="fetchProgressData.isError"
            class="xui-std-btn"
            @click="fetchProgressVisible = false"
          >
            关闭
          </button>
          <button
            v-if="fetchProgressData.isDone"
            class="xui-primary-btn"
            @click="finishFetchAndCloseDialog"
          >
            进入卡片池 ({{ fetchProgressData.alive_count || 0 }})
          </button>
        </div>
      </template>
    </el-dialog>
    <!-- 上传母本到远程指定目标弹窗 (支持 SMB / FTP / WebDAV / 本地UNC，默认覆盖替换) -->
    <el-dialog
      v-model="remoteModalVisible"
      title="上传母本至指定目标 (SMB / FTP / WebDAV)"
      width="640px"
      class="xui-custom-dialog remote-upload-dialog"
    >
      <div class="remote-dialog-body">
        <!-- 目标母本与预设选择 -->
        <div class="remote-top-bar">
          <div class="remote-target-select-row">
            <span class="r-label">要上传的母本:</span>
            <el-select v-model="targetProfileForUpload" size="small" class="target-profile-select">
              <el-option
                v-for="p in profileList"
                :key="p.name"
                :label="p.name"
                :value="p.name"
              />
            </el-select>
          </div>

          <div class="remote-preset-select-row" v-if="savedRemoteTargets.length > 0">
            <span class="r-label">常用目标:</span>
            <el-select
              v-model="selectedRemoteTargetId"
              placeholder="载入常用目标"
              size="small"
              style="width: 170px;"
              @change="applyRemoteTargetPreset"
              clearable
            >
              <el-option
                v-for="t in savedRemoteTargets"
                :key="t.id"
                :label="t.name"
                :value="t.id"
              />
            </el-select>
            <el-popconfirm
              v-if="selectedRemoteTargetId"
              title="确定删除此常用目标？"
              @confirm="handleDeleteRemoteTarget(selectedRemoteTargetId)"
            >
              <template #reference>
                <el-button size="small" type="danger" link>删除目标</el-button>
              </template>
            </el-popconfirm>
          </div>
        </div>

        <!-- 协议切换栏 (3X-UI 风格胶囊组) -->
        <div class="protocol-tabs-wrap">
          <div class="protocol-tabs-group">
            <button
              class="p-tab-btn"
              :class="{ active: remoteForm.protocol === 'webdav' }"
              @click="switchRemoteProtocol('webdav')"
            >
              WebDAV
            </button>
            <button
              class="p-tab-btn"
              :class="{ active: remoteForm.protocol === 'smb' }"
              @click="switchRemoteProtocol('smb')"
            >
              SMB (Samba)
            </button>
            <button
              class="p-tab-btn"
              :class="{ active: remoteForm.protocol === 'ftp' }"
              @click="switchRemoteProtocol('ftp')"
            >
              FTP
            </button>
            <button
              class="p-tab-btn"
              :class="{ active: remoteForm.protocol === 'local' }"
              @click="switchRemoteProtocol('local')"
            >
              本地/共享路径
            </button>
          </div>
        </div>

        <!-- 表单区域 -->
        <el-form label-position="top" class="remote-upload-form">
          <!-- WebDAV -->
          <template v-if="remoteForm.protocol === 'webdav'">
            <el-form-item label="WebDAV 完整 URL">
              <el-input
                v-model="remoteForm.url"
                placeholder="例如: http://192.168.1.1:5005/dav 或 http://.../dav/clash.yaml"
              />
            </el-form-item>
            <div class="form-cols-2">
              <el-form-item label="用户名 (选填)">
                <el-input v-model="remoteForm.username" placeholder="留空为无认证" />
              </el-form-item>
              <el-form-item label="密码 (选填)">
                <el-input v-model="remoteForm.password" type="password" show-password placeholder="密码" />
              </el-form-item>
            </div>
            <div class="form-tip-line">
              只需填至目标文件夹即可（系统自动以母本名称保存），也支持具体指定文件名。适用于 Alist、群晖、Nextcloud 等。
            </div>
          </template>

          <!-- SMB (Samba) -->
          <template v-else-if="remoteForm.protocol === 'smb'">
            <el-form-item label="服务器 IP / 主机名 (支持直接输入完整 UNC 路径如 \192.168.1.1\share\clash.yaml)">
              <el-input v-model="remoteForm.server" placeholder="例如: 192.168.1.1" />
            </el-form-item>
            <div class="form-cols-2">
              <el-form-item label="共享文件夹 (Share Name)">
                <el-input v-model="remoteForm.share" placeholder="例如: share 或 data" />
              </el-form-item>
              <el-form-item label="远程路径 / 目标文件名 (选填，仅填子文件夹即可)">
                <el-input v-model="remoteForm.path" placeholder="例如: openclash 或 openclash/config.yaml (留空默认根目录)" />
              </el-form-item>
            </div>
            <div class="form-cols-3">
              <el-form-item label="用户名 (选填)">
                <el-input v-model="remoteForm.username" placeholder="匿名请留空" />
              </el-form-item>
              <el-form-item label="密码 (选填)">
                <el-input v-model="remoteForm.password" type="password" show-password placeholder="密码" />
              </el-form-item>
              <el-form-item label="端口">
                <el-input v-model="remoteForm.port" placeholder="445" />
              </el-form-item>
            </div>
            <div class="form-tip-line">
              只需填子目录即可（自动以母本文件名保存），也支持具体指定文件名。适用于 Windows 共享、NAS、软路由 SMB。
            </div>
          </template>

          <!-- FTP -->
          <template v-else-if="remoteForm.protocol === 'ftp'">
            <div class="form-cols-2-1">
              <el-form-item label="FTP 主机地址 (IP 或域名)">
                <el-input v-model="remoteForm.host" placeholder="例如: 192.168.1.1" />
              </el-form-item>
              <el-form-item label="端口">
                <el-input v-model="remoteForm.port" placeholder="21" />
              </el-form-item>
            </div>
            <el-form-item label="远程保存绝对路径 (填文件夹或具体文件名均可)">
              <el-input v-model="remoteForm.path" placeholder="例如: /etc/openclash/config 或 .../config.yaml" />
            </el-form-item>
            <div class="form-cols-2">
              <el-form-item label="用户名">
                <el-input v-model="remoteForm.username" placeholder="例如: root 或 anonymous" />
              </el-form-item>
              <el-form-item label="密码">
                <el-input v-model="remoteForm.password" type="password" show-password placeholder="密码" />
              </el-form-item>
            </div>
            <div class="form-tip-line">
              填至目标文件夹即可（自动以母本文件名保存，并自动递归创建父目录），也支持具体指定文件名。
            </div>
          </template>

          <!-- 本地 / UNC 路径 -->
          <template v-else>
            <el-form-item label="目标本地路径 / 局域网 UNC 共享路径 (填文件夹或具体文件名均可)">
              <el-input
                v-model="remoteForm.path"
                placeholder="例如: D:\OpenClash 或 \\192.168.1.1\share\config.yaml"
              />
            </el-form-item>
            <div class="form-tip-line">
              填文件夹即可（自动以母本文件名保存），支持本地磁盘、已映射网络驱动器或局域网 UNC 共享。
            </div>
          </template>

          <!-- 选项栏 -->
          <div class="remote-options-box">
            <div class="opt-row">
              <el-checkbox v-model="remoteForm.overwrite" :disabled="true">
                <span class="opt-txt">默认覆盖替换目标文件 (已启用)</span>
              </el-checkbox>
            </div>
            <div class="opt-row save-target-row">
              <el-checkbox v-model="saveAsTargetOption">
                <span class="opt-txt">同时保存为常用目标 (便于下次一键上传)</span>
              </el-checkbox>
              <el-input
                v-if="saveAsTargetOption"
                v-model="saveTargetName"
                placeholder="为常用目标命名 (如: OpenWrt主路由)"
                size="small"
                style="width: 220px; margin-left: 12px;"
              />
            </div>
          </div>
        </el-form>
      </div>

      <template #footer>
        <div class="remote-footer-vertical">
          <div class="remote-footer-row1">
            <button
              class="xui-std-btn remote-test-conn-btn"
              :disabled="testingRemote || uploadingRemote"
              @click="handleTestRemoteConnection"
            >
              <el-icon v-if="testingRemote" class="is-loading"><Loading /></el-icon>
              <span>{{ testingRemote ? '测试中...' : '测试连接' }}</span>
            </button>
            <button class="xui-std-btn remote-cancel-btn" @click="remoteModalVisible = false">取消</button>
          </div>
          <button
            class="xui-primary-btn remote-confirm-upload-btn"
            :disabled="uploadingRemote"
            @click="handleUploadToRemote"
          >
            <el-icon v-if="uploadingRemote" class="is-loading"><Loading /></el-icon>
            <el-icon v-else><Upload /></el-icon>
            <span>{{ uploadingRemote ? '上传传输中...' : '确认上传并覆盖替换' }}</span>
          </button>
        </div>
      </template>
    </el-dialog>

    <!-- 修改网页访问密码弹窗 (Docker 模式) -->
    <el-dialog
      v-model="changePasswordDialogVisible"
      title="修改访问密码"
      width="440px"
      class="xui-custom-dialog"
    >
      <el-form label-position="top">
        <el-form-item label="当前原访问密码">
          <el-input v-model="changePasswordForm.old_password" type="password" show-password placeholder="请输入当前密码" />
        </el-form-item>
        <el-form-item label="新访问密码">
          <el-input v-model="changePasswordForm.new_password" type="password" show-password placeholder="请输入新密码 (至少4位)" />
        </el-form-item>
        <el-form-item label="确认新访问密码">
          <el-input v-model="changePasswordForm.confirm_password" type="password" show-password placeholder="请再次输入新密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <button class="xui-std-btn" @click="changePasswordDialogVisible = false">取消</button>
        <button
          class="xui-primary-btn"
          style="margin-left: 8px;"
          :disabled="submittingChangePassword"
          @click="handleConfirmChangePassword"
        >
          {{ submittingChangePassword ? '正在修改...' : '确认修改' }}
        </button>
      </template>
    </el-dialog>

    <!-- 手机端底部吸底导入操作栏 -->
    <div v-if="hasFetched && selectedNodeIds.length > 0" class="mobile-sticky-import-bar">
      <div class="msi-left">
        <span class="msi-count">已选 <strong>{{ selectedNodeIds.length }}</strong> 个节点</span>
        <button type="button" class="msi-clear-btn" @click="selectNone">取消</button>
      </div>
      <button type="button" class="xui-primary-btn msi-import-btn" @click="openImportDrawer">
        <el-icon><Upload /></el-icon>
        <span>导入所选</span>
      </button>
    </div>
    </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Folder, Collection, Download, Search,
  Upload, Check, Plus, UploadFilled,
  DocumentCopy, Connection, Files, CircleCheck, CircleClose, Loading, Link,
  Close, Delete, Edit, Lock, Key, Odometer, Location,
  FullScreen, Aim, Setting
} from '@element-plus/icons-vue'
import * as api from './api'
import { getNodeLocation, formatNodeNameWithFlag, getNodeIdentityKey, stripSubscriptionUserInfo, correctNodeNameToRealCountry } from './utils/location'
import YamlCodeEditor from './components/YamlCodeEditor.vue'

// 访问认证与安全模式状态 (针对 Docker 容器网页密码保护)
const authStatus = ref({
  loading: true,
  auth_required: false,
  is_docker: false,
  is_initialized: true,
  logged_in: true
})
const initPasswordForm = ref({ password: '', confirm_password: '' })
const loginPassword = ref('')
const authErrorMessage = ref('')
const submittingAuth = ref(false)

// 手机端：测速接口折叠开关
const mobileFetchSettingsOpen = ref(false)

// 修改密码弹窗状态
const changePasswordDialogVisible = ref(false)
const changePasswordForm = ref({ old_password: '', new_password: '', confirm_password: '' })
const submittingChangePassword = ref(false)

const checkAuthStatus = async () => {
  authStatus.value.loading = true
  authErrorMessage.value = ''
  try {
    const res = await api.getAuthStatus()
    authStatus.value = {
      loading: false,
      auth_required: Boolean(res.data.auth_required),
      is_docker: Boolean(res.data.is_docker),
      is_initialized: Boolean(res.data.is_initialized),
      logged_in: Boolean(res.data.logged_in)
    }
  } catch (err) {
    console.error('获取认证状态失败:', err)
    authStatus.value.loading = false
  }
}

// 供 axios 响应拦截器 401 触发的全局失效通知
window.__handleAuthExpired = () => {
  if (authStatus.value.auth_required) {
    authStatus.value.logged_in = false
    ElMessage.warning('登录凭证已失效，请重新输入密码')
  }
}

const handleInitPassword = async () => {
  const p1 = initPasswordForm.value.password.trim()
  const p2 = initPasswordForm.value.confirm_password.trim()
  authErrorMessage.value = ''
  if (!p1) {
    authErrorMessage.value = '请输入访问密码'
    return
  }
  if (p1.length < 4) {
    authErrorMessage.value = '为保障安全，密码长度不能少于 4 位字符'
    return
  }
  if (p1 !== p2) {
    authErrorMessage.value = '两次输入的密码不一致，请重新确认'
    return
  }

  submittingAuth.value = true
  try {
    const res = await api.initAuth(p1, p2)
    if (res.data.token) {
      localStorage.setItem('ymlmanage_token', res.data.token)
    }
    authStatus.value.is_initialized = true
    authStatus.value.logged_in = true
    ElMessage.success('系统访问密码设置成功，已为您自动登录！')
    await initAppContent()
  } catch (err) {
    authErrorMessage.value = err.response?.data?.detail || err.message || '初始化失败，请重试'
  } finally {
    submittingAuth.value = false
  }
}

const handleLogin = async () => {
  const pwd = loginPassword.value.trim()
  authErrorMessage.value = ''
  if (!pwd) {
    authErrorMessage.value = '请输入访问密码'
    return
  }

  submittingAuth.value = true
  try {
    const res = await api.loginAuth(pwd)
    if (res.data.token) {
      localStorage.setItem('ymlmanage_token', res.data.token)
    }
    authStatus.value.logged_in = true
    ElMessage.success('验证成功，已进入控制台')
    await initAppContent()
  } catch (err) {
    authErrorMessage.value = err.response?.data?.detail || '访问密码错误，请重新输入'
  } finally {
    submittingAuth.value = false
  }
}

const openChangePasswordDialog = () => {
  changePasswordForm.value = { old_password: '', new_password: '', confirm_password: '' }
  changePasswordDialogVisible.value = true
}

const handleConfirmChangePassword = async () => {
  const f = changePasswordForm.value
  if (!f.old_password) {
    ElMessage.warning('请输入当前旧密码')
    return
  }
  if (!f.new_password || f.new_password.length < 4) {
    ElMessage.warning('新密码长度不能少于 4 位字符')
    return
  }
  if (f.new_password !== f.confirm_password) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }

  submittingChangePassword.value = true
  try {
    const res = await api.changePassword(f)
    if (res.data.token) {
      localStorage.setItem('ymlmanage_token', res.data.token)
    }
    changePasswordDialogVisible.value = false
    ElMessage.success('访问密码已成功修改并已更新登录凭证！')
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || err.message || '修改密码失败')
  } finally {
    submittingChangePassword.value = false
  }
}

const profileList = ref([])
const currentProfile = ref('')
const currentGroups = ref([])
const currentProxyCount = ref(0)

const savedSources = ref([])
const selectedSourceId = ref('')
const testUrlsList = ref([])
const activeTestUrl = ref('http://cp.cloudflare.com/generate_204')
const filterDeadOption = ref(true)

const isDomesticTestUrl = computed(() => {
  const u = activeTestUrl.value || ''
  return u.includes('miui') || u.includes('hicloud') || u.includes('vivo') || u.includes('qualcomm')
})

const fetchUrl = ref('')
const fetching = ref(false)
const hasFetched = ref(false)
const fetchedNodes = ref([])
const totalRawCount = ref(0)
const filteredCount = ref(0)
const newCount = ref(0)
const existingCount = ref(0)
const ipLocationMap = ref({})

const resolveMissingLocations = async (nodes = []) => {
  if (!nodes || nodes.length === 0) return
  const unknownServers = new Set()
  for (const n of nodes) {
    if (!n) continue
    const loc = getNodeLocation(n, ipLocationMap.value)
    if (loc.code === 'UN' && n.server) {
      unknownServers.add(String(n.server).trim())
    }
  }
  const toQuery = Array.from(unknownServers).filter(s => s && !ipLocationMap.value[s])
  if (toQuery.length === 0) return

  try {
    const res = await api.lookupIpLocations(toQuery)
    if (res && res.data && res.data.data) {
      ipLocationMap.value = {
        ...ipLocationMap.value,
        ...res.data.data
      }
    }
  } catch (err) {
    // 忽略异步网络归属地查询异常
  }
}

const searchKeyword = ref('')
const selectedNodeIds = ref([])



// 提取节点进度弹窗状态
const fetchProgressVisible = ref(false)
const fetchProgressData = ref({
  percent: 10,
  step: 1,
  msg: '正在连接订阅服务器拉取配置数据...',
  total_raw: 0,
  alive_count: 0,
  filtered_count: 0,
  isDone: false,
  isError: false
})
let fetchAbortController = null
let fetchAutoCloseTimer = null

const getStepClass = (stepNum) => {
  if (fetchProgressData.value.isError) {
    if (fetchProgressData.value.step === stepNum) return 'step-error'
    if (fetchProgressData.value.step > stepNum) return 'step-done'
    return 'step-pending'
  }
  if (fetchProgressData.value.step > stepNum || fetchProgressData.value.isDone) {
    return 'step-done'
  }
  if (fetchProgressData.value.step === stepNum) {
    return 'step-active'
  }
  return 'step-pending'
}

let currentFetchTaskId = ''
const skippingFetchTest = ref(false)

const skipFetchTestProgress = async () => {
  if (!currentFetchTaskId || skippingFetchTest.value) return
  skippingFetchTest.value = true
  fetchProgressData.value.msg = '正在跳过剩余测速，准备载入节点列表...'
  try {
    await api.skipFetchTest(currentFetchTaskId)
  } catch (err) {
    console.error('跳过测试请求失败', err)
  }
}

const cancelFetchProgress = () => {
  if (fetchAbortController) {
    fetchAbortController.abort()
  }
  fetchProgressVisible.value = false
  fetching.value = false
  skippingFetchTest.value = false
  ElMessage.info('已取消提取')
}

const finishFetchAndCloseDialog = () => {
  if (fetchAutoCloseTimer) {
    clearTimeout(fetchAutoCloseTimer)
    fetchAutoCloseTimer = null
  }
  fetchProgressVisible.value = false
  selectedNodeIds.value = []
}

// 导入抽屉与持久化
const importDrawerVisible = ref(false)
const GROUPS_STORAGE_KEY_PREFIX = 'yml_manage_selected_groups_'
const OVERWRITE_STORAGE_KEY = 'yml_manage_inject_overwrite'

const getSavedOverwriteOption = () => {
  try {
    const saved = localStorage.getItem(OVERWRITE_STORAGE_KEY)
    if (saved !== null) return saved === 'true'
  } catch (e) {
    console.error('获取覆盖选项失败', e)
  }
  return true
}

const overwriteOption = ref(getSavedOverwriteOption())

watch(overwriteOption, (val) => {
  try {
    localStorage.setItem(OVERWRITE_STORAGE_KEY, String(val))
  } catch (e) {
    console.error('保存覆盖选项失败', e)
  }
})

const selectedGroupNames = ref([])
const importing = ref(false)

const saveCurrentGroupSelection = () => {
  if (!currentProfile.value || currentGroups.value.length === 0) return
  try {
    const storageKey = GROUPS_STORAGE_KEY_PREFIX + currentProfile.value
    localStorage.setItem(storageKey, JSON.stringify(selectedGroupNames.value))
  } catch (e) {
    console.error('保存策略组勾选状态失败', e)
  }
}

watch(selectedGroupNames, () => {
  saveCurrentGroupSelection()
}, { deep: true })

const loadSavedGroupSelection = () => {
  if (!currentProfile.value || currentGroups.value.length === 0) return
  const storageKey = GROUPS_STORAGE_KEY_PREFIX + currentProfile.value
  try {
    const saved = localStorage.getItem(storageKey)
    if (saved !== null) {
      const parsed = JSON.parse(saved)
      if (Array.isArray(parsed) && parsed.length > 0) {
        const validNames = new Set(currentGroups.value.map(g => g.name))
        const matched = parsed.filter(name => validNames.has(name))
        if (matched.length > 0) {
          selectedGroupNames.value = matched
          return
        }
      }
    }
  } catch (e) {
    console.error('解析策略组勾选状态失败', e)
  }
  // 若未保存过偏好或之前被重置，默认全选当前母本已有策略组
  selectedGroupNames.value = currentGroups.value.map(g => g.name)
  saveCurrentGroupSelection()
}

// 模态框
const profileModalVisible = ref(false)
const profileActiveTab = ref('list')
const newProfileName = ref('')
const newProfileUrl = ref('')
const downloadingProfile = ref(false)
const uploadedFile = ref(null)
const uploadingProfile = ref(false)
const templateProfileName = ref('母本模板副本')

const sourceModalVisible = ref(false)
const addSourceDialogVisible = ref(false)
const sourceForm = ref({ name: '', url: '', notes: '' })

// 远程同步与上传 (SMB / FTP / WebDAV)
const remoteModalVisible = ref(false)
const targetProfileForUpload = ref('')
const savedRemoteTargets = ref([])
const selectedRemoteTargetId = ref('')
const saveAsTargetOption = ref(false)
const saveTargetName = ref('')
const testingRemote = ref(false)
const uploadingRemote = ref(false)

const STORAGE_KEY = 'yml_manage_remote_form_state'

const defaultProtocolState = {
  webdav: { url: '', username: '', password: '' },
  smb: { server: '', share: '', path: '', port: '445', username: '', password: '' },
  ftp: { host: '', port: '21', path: '', username: '', password: '' },
  local: { path: '' }
}

const getStoredProtocolState = () => {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) return JSON.parse(raw)
  } catch (e) {
    console.error('解析远程上传存储失败', e)
  }
  return {
    lastProtocol: 'webdav',
    selectedPresetId: '',
    ...defaultProtocolState
  }
}

const initialStoredState = getStoredProtocolState()
const initialProto = initialStoredState.lastProtocol || 'webdav'
const initialProtoData = initialStoredState[initialProto] || {}

const remoteForm = ref({
  protocol: initialProto,
  url: initialStoredState.webdav?.url || '',
  server: initialStoredState.smb?.server || '',
  share: initialStoredState.smb?.share || '',
  host: initialStoredState.ftp?.host || '',
  port: initialProto === 'ftp' ? (initialStoredState.ftp?.port || '21') : (initialStoredState.smb?.port || '445'),
  path: initialProtoData.path || '',
  username: initialProtoData.username || '',
  password: initialProtoData.password || '',
  overwrite: true
})

const saveFormToStorage = () => {
  try {
    const curr = getStoredProtocolState()
    curr.lastProtocol = remoteForm.value.protocol
    curr.selectedPresetId = selectedRemoteTargetId.value
    if (remoteForm.value.protocol === 'webdav') {
      curr.webdav = {
        url: remoteForm.value.url,
        username: remoteForm.value.username,
        password: remoteForm.value.password
      }
    } else if (remoteForm.value.protocol === 'smb') {
      curr.smb = {
        server: remoteForm.value.server,
        share: remoteForm.value.share,
        path: remoteForm.value.path,
        port: remoteForm.value.port || '445',
        username: remoteForm.value.username,
        password: remoteForm.value.password
      }
    } else if (remoteForm.value.protocol === 'ftp') {
      curr.ftp = {
        host: remoteForm.value.host,
        port: remoteForm.value.port || '21',
        path: remoteForm.value.path,
        username: remoteForm.value.username,
        password: remoteForm.value.password
      }
    } else if (remoteForm.value.protocol === 'local') {
      curr.local = {
        path: remoteForm.value.path
      }
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(curr))
  } catch (e) {
    console.error('保存远程上传表单到本地存储失败', e)
  }
}

watch(remoteForm, () => {
  saveFormToStorage()
}, { deep: true })

const openRemoteUploadDialog = (profileName) => {
  targetProfileForUpload.value = profileName || currentProfile.value
  remoteModalVisible.value = true
  loadRemoteTargets()
}

const switchRemoteProtocol = (proto) => {
  saveFormToStorage()
  remoteForm.value.protocol = proto
  const curr = getStoredProtocolState()
  const pData = curr[proto] || {}

  if (proto === 'webdav') {
    remoteForm.value.url = pData.url || ''
    remoteForm.value.username = pData.username || ''
    remoteForm.value.password = pData.password || ''
  } else if (proto === 'smb') {
    remoteForm.value.server = pData.server || ''
    remoteForm.value.share = pData.share || ''
    remoteForm.value.path = pData.path || ''
    remoteForm.value.port = pData.port || '445'
    remoteForm.value.username = pData.username || ''
    remoteForm.value.password = pData.password || ''
  } else if (proto === 'ftp') {
    remoteForm.value.host = pData.host || ''
    remoteForm.value.port = pData.port || '21'
    remoteForm.value.path = pData.path || ''
    remoteForm.value.username = pData.username || ''
    remoteForm.value.password = pData.password || ''
  } else if (proto === 'local') {
    remoteForm.value.path = pData.path || ''
  }

  saveFormToStorage()
}

const loadRemoteTargets = async () => {
  try {
    const res = await api.getRemoteTargets()
    savedRemoteTargets.value = res.data || []
    const curr = getStoredProtocolState()
    if (curr.selectedPresetId && savedRemoteTargets.value.some(t => t.id === curr.selectedPresetId)) {
      selectedRemoteTargetId.value = curr.selectedPresetId
    }
  } catch (err) {
    console.error('加载远程目标失败', err)
  }
}

const applyRemoteTargetPreset = (id) => {
  if (!id) {
    selectedRemoteTargetId.value = ''
    saveFormToStorage()
    return
  }
  const t = savedRemoteTargets.value.find(item => item.id === id)
  if (t) {
    const proto = t.protocol || 'webdav'
    remoteForm.value.protocol = proto
    remoteForm.value.url = t.url || ''
    remoteForm.value.server = t.server || t.host || ''
    remoteForm.value.host = t.host || t.server || ''
    remoteForm.value.port = t.port || (proto === 'ftp' ? '21' : proto === 'smb' ? '445' : '')
    remoteForm.value.share = t.share || ''
    remoteForm.value.path = t.path || ''
    remoteForm.value.username = t.username || ''
    remoteForm.value.password = t.password || ''
    remoteForm.value.overwrite = t.overwrite !== false
    saveFormToStorage()
  }
}

const handleDeleteRemoteTarget = async (id) => {
  try {
    await api.deleteRemoteTarget(id)
    ElMessage.success('已删除常用目标')
    selectedRemoteTargetId.value = ''
    await loadRemoteTargets()
  } catch (err) {
    ElMessage.error('删除目标失败: ' + (err.response?.data?.detail || err.message))
  }
}

const handleTestRemoteConnection = async () => {
  testingRemote.value = true
  try {
    const res = await api.testRemoteConnection({
      protocol: remoteForm.value.protocol,
      config: remoteForm.value
    })
    ElMessage.success(res.data.message || '连接测试成功！')
  } catch (err) {
    ElMessage.error(err.response?.data?.detail || err.message || '连接失败')
  } finally {
    testingRemote.value = false
  }
}

const handleUploadToRemote = async () => {
  if (!targetProfileForUpload.value) {
    ElMessage.warning('请选择要上传的母本')
    return
  }
  uploadingRemote.value = true
  try {
    const res = await api.uploadProfileToRemote({
      profile_name: targetProfileForUpload.value,
      protocol: remoteForm.value.protocol,
      config: remoteForm.value,
      overwrite: remoteForm.value.overwrite,
      save_target: saveAsTargetOption.value,
      target_name: saveTargetName.value
    })
    ElMessage.success({
      message: res.data.message || '上传成功，已默认覆盖替换！',
      duration: 5000
    })
    remoteModalVisible.value = false
    saveAsTargetOption.value = false
    saveTargetName.value = ''
    await loadRemoteTargets()
  } catch (err) {
    ElMessage.error('上传失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    uploadingRemote.value = false
  }
}

const handleDeleteBackup = async (filename) => {
  try {
    const res = await api.deleteBackup(backupProfileName.value, filename)
    ElMessage.success(res.data.message || '已成功删除快照')
    await openBackups(backupProfileName.value)
    await loadProfiles()
  } catch (err) {
    ElMessage.error('删除快照失败: ' + (err.response?.data?.detail || err.message))
  }
}

// 可视化编辑与源码编辑器
const profileEditorVisible = ref(false)
const isEditorFullscreen = ref(false)
const editorProfileName = ref('')
const editorActiveTab = ref('groups') // groups | proxies | yaml
const loadingEditorData = ref(false)
const savingEditor = ref(false)

const editorProxies = ref([])
const editorGroups = ref([])
const editorRules = ref([])
const editorRulesCount = ref(0)
const rawYamlContent = ref('')
const testingProfileDelays = ref(false)

// 策略组子状态
const groupSearchQuery = ref('')
const selectedEditGroup = ref(null)
const nodesToAddToCurrentGroup = ref([])
const addGroupDialogVisible = ref(false)
const newGroupForm = ref({ name: '', type: 'select', url: 'http://cp.cloudflare.com/generate_204', interval: 300, tolerance: 50 })
const newGroupRules = ref([])
const newGroupRuleType = ref('DOMAIN-SUFFIX')
const newGroupRulePayload = ref('')

// 节点子状态
const proxySearchQuery = ref('')
const editNodeModalVisible = ref(false)
const isEditingExistingNode = ref(false)
const nodeAddMode = ref('link') // link | form
const nodeLinkInput = ref('')
const currentNodeForm = ref({
  name: '',
  type: 'hysteria2',
  server: '',
  port: 443,
  password: '',
  sni: '',
  'skip-cert-verify': true,
  'hop-interval': ''
})

// 判断当前表单中的节点是否属于端口跳跃节点
const isPortHopNode = computed(() => {
  const p = String(currentNodeForm.value?.port || '').trim()
  const ps = String(currentNodeForm.value?.ports || '').trim()
  const rawHop = currentNodeForm.value?.['hop-interval'] ?? currentNodeForm.value?.['hop_interval']
  const hasHop = rawHop !== undefined && rawHop !== null && rawHop !== ''
  return p.includes('-') || p.includes(',') || ps.includes('-') || ps.includes(',') || hasHop
})

// 添加节点时要添加到的策略组
const newNodeTargetGroupNames = ref([])

// 单节点增减所属策略组弹窗状态
const nodeGroupsModalVisible = ref(false)
const currentNodeForGroups = ref(null)
const selectedGroupNamesForNode = ref([])
const nodeGroupsSearchQuery = ref('')

const filteredGroupsForNodeModal = computed(() => {
  const q = nodeGroupsSearchQuery.value.trim().toLowerCase()
  if (!q) return editorGroups.value
  return editorGroups.value.filter(g =>
    (g.name || '').toLowerCase().includes(q) ||
    (g.type || '').toLowerCase().includes(q)
  )
})

const openNodeGroupsModal = (node) => {
  currentNodeForGroups.value = node
  nodeGroupsSearchQuery.value = ''
  selectedGroupNamesForNode.value = editorGroups.value
    .filter(g => (g.proxies || []).includes(node.name))
    .map(g => g.name)
  nodeGroupsModalVisible.value = true
}

const toggleGroupForNode = (grpName) => {
  const idx = selectedGroupNamesForNode.value.indexOf(grpName)
  if (idx !== -1) {
    selectedGroupNamesForNode.value.splice(idx, 1)
  } else {
    selectedGroupNamesForNode.value.push(grpName)
  }
}

const selectAllGroupsForNode = () => {
  const currentSet = new Set(selectedGroupNamesForNode.value)
  filteredGroupsForNodeModal.value.forEach(g => currentSet.add(g.name))
  selectedGroupNamesForNode.value = Array.from(currentSet)
}

const invertGroupsForNode = () => {
  const currentSet = new Set(selectedGroupNamesForNode.value)
  filteredGroupsForNodeModal.value.forEach(g => {
    if (currentSet.has(g.name)) {
      currentSet.delete(g.name)
    } else {
      currentSet.add(g.name)
    }
  })
  selectedGroupNamesForNode.value = Array.from(currentSet)
}

const confirmSaveNodeGroups = () => {
  const node = currentNodeForGroups.value
  if (!node) return
  const nodeName = node.name
  const targetSet = new Set(selectedGroupNamesForNode.value)

  let added = 0
  let removed = 0

  editorGroups.value.forEach(g => {
    if (!g.proxies) g.proxies = []
    const has = g.proxies.includes(nodeName)
    const shouldHave = targetSet.has(g.name)
    if (shouldHave && !has) {
      g.proxies.push(nodeName)
      added++
    } else if (!shouldHave && has) {
      g.proxies = g.proxies.filter(p => p !== nodeName)
      removed++
    }
  })

  nodeGroupsModalVisible.value = false
  ElMessage.success(`已更新节点「${nodeName}」所属策略组 (当前属于 ${targetSet.size} 个组)`)
}
let oldEditingNodeName = ''

// 节点列表多选状态
const selectedEditorNodeNames = ref([])

const isEditorNodeSelected = (nodeName) => {
  return selectedEditorNodeNames.value.includes(nodeName)
}

const toggleEditorNodeSelection = (nodeName) => {
  const idx = selectedEditorNodeNames.value.indexOf(nodeName)
  if (idx > -1) {
    selectedEditorNodeNames.value.splice(idx, 1)
  } else {
    selectedEditorNodeNames.value.push(nodeName)
  }
}

const selectAllFilteredEditorProxies = () => {
  selectedEditorNodeNames.value = filteredEditorProxies.value.map(p => p.name)
}

const deselectAllEditorProxies = () => {
  selectedEditorNodeNames.value = []
}

const handleDeleteSelectedProxies = () => {
  if (selectedEditorNodeNames.value.length === 0) return
  const toDelete = new Set(selectedEditorNodeNames.value)
  const count = toDelete.size

  editorProxies.value = editorProxies.value.filter(p => !toDelete.has(p.name))

  editorGroups.value.forEach(g => {
    if (g.proxies) {
      g.proxies = g.proxies.filter(p => !toDelete.has(p))
    }
  })

  selectedEditorNodeNames.value = []
  ElMessage.success(`已删除 ${count} 个选中节点`)
}

// 选中节点批量/单选编辑弹窗状态
const editSelectedNodesModalVisible = ref(false)
const editNodesForm = ref({
  sub_source: '',
  group_mode: 'add', // 'add' 增量加入 | 'set' 覆盖设定 | 'remove' 批量移出
  target_groups: [],
  search_query: ''
})

// 汇总母本中已存在的所有订阅源名称（常用源 + 各节点实际归属）
const allExistingSourceNames = computed(() => {
  const set = new Set(['自建节点'])
  if (savedSources.value && Array.isArray(savedSources.value)) {
    savedSources.value.forEach(s => {
      if (s && s.name && s.name.trim()) set.add(s.name.trim())
    })
  }
  if (editorProxies.value && Array.isArray(editorProxies.value)) {
    editorProxies.value.forEach(p => {
      const src = getNodeSubSource(p)
      if (src && src.trim() && src !== '自建节点' && src !== '外部订阅' && src !== '母本内置') {
        set.add(src.trim())
      }
    })
  }
  return Array.from(set)
})

const filteredGroupsForBatchEditModal = computed(() => {
  const q = editNodesForm.value.search_query.trim().toLowerCase()
  if (!q) return editorGroups.value
  return editorGroups.value.filter(g =>
    (g.name || '').toLowerCase().includes(q) ||
    (g.type || '').toLowerCase().includes(q)
  )
})

const openEditSelectedNodesModal = () => {
  if (selectedEditorNodeNames.value.length === 0) return

  editNodesForm.value.search_query = ''

  if (selectedEditorNodeNames.value.length === 1) {
    // 单选节点
    const nodeName = selectedEditorNodeNames.value[0]
    const node = editorProxies.value.find(p => p.name === nodeName)
    editNodesForm.value.sub_source = node ? getNodeSubSource(node) : ''
    editNodesForm.value.group_mode = 'set' // 单选默认为覆盖设定 (即直接维护所属策略组)
    editNodesForm.value.target_groups = editorGroups.value
      .filter(g => (g.proxies || []).includes(nodeName))
      .map(g => g.name)
  } else {
    // 多选 / 全选节点
    const selectedNodes = editorProxies.value.filter(p => selectedEditorNodeNames.value.includes(p.name))
    const sources = new Set(selectedNodes.map(p => getNodeSubSource(p)))
    // 若所有选中节点同属于一个订阅源，则默认回显该订阅源；否则留空
    editNodesForm.value.sub_source = sources.size === 1 ? Array.from(sources)[0] : ''
    editNodesForm.value.group_mode = 'add' // 多选推荐默认为增量加入策略组
    editNodesForm.value.target_groups = []
  }

  editSelectedNodesModalVisible.value = true
}

const toggleGroupForBatchEdit = (grpName) => {
  const idx = editNodesForm.value.target_groups.indexOf(grpName)
  if (idx !== -1) {
    editNodesForm.value.target_groups.splice(idx, 1)
  } else {
    editNodesForm.value.target_groups.push(grpName)
  }
}

const selectAllGroupsForBatchEdit = () => {
  const currentSet = new Set(editNodesForm.value.target_groups)
  filteredGroupsForBatchEditModal.value.forEach(g => currentSet.add(g.name))
  editNodesForm.value.target_groups = Array.from(currentSet)
}

const clearAllGroupsForBatchEdit = () => {
  editNodesForm.value.target_groups = []
}

const invertGroupsForBatchEdit = () => {
  const currentSet = new Set(editNodesForm.value.target_groups)
  filteredGroupsForBatchEditModal.value.forEach(g => {
    if (currentSet.has(g.name)) {
      currentSet.delete(g.name)
    } else {
      currentSet.add(g.name)
    }
  })
  editNodesForm.value.target_groups = Array.from(currentSet)
}

const confirmSaveBatchEditNodes = () => {
  const nodeNames = selectedEditorNodeNames.value
  if (!nodeNames || nodeNames.length === 0) return

  const newSubSource = (editNodesForm.value.sub_source || '').trim()
  const targetGroups = editNodesForm.value.target_groups || []
  const mode = editNodesForm.value.group_mode
  const isSingle = nodeNames.length === 1

  // 1. 更新选中节点的订阅源 (若未填写或多选时留空，则不改变原订阅源)
  if (newSubSource) {
    editorProxies.value.forEach(p => {
      if (nodeNames.includes(p.name)) {
        p.sub_source = newSubSource
      }
    })
  }

  // 2. 更新策略组归属
  if (isSingle || mode === 'set') {
    // 覆盖设定：勾选的策略组包含该节点，未勾选的策略组移除该节点
    const targetSet = new Set(targetGroups)
    const nodeSet = new Set(nodeNames)
    editorGroups.value.forEach(g => {
      if (!g.proxies) g.proxies = []
      if (targetSet.has(g.name)) {
        nodeNames.forEach(n => {
          if (!g.proxies.includes(n)) g.proxies.push(n)
        })
      } else {
        g.proxies = g.proxies.filter(n => !nodeSet.has(n))
      }
    })
  } else if (mode === 'add') {
    // 增量加入：将选中节点加入勾选的策略组
    if (targetGroups.length > 0) {
      const targetSet = new Set(targetGroups)
      editorGroups.value.forEach(g => {
        if (targetSet.has(g.name)) {
          if (!g.proxies) g.proxies = []
          nodeNames.forEach(n => {
            if (!g.proxies.includes(n)) g.proxies.push(n)
          })
        }
      })
    }
  } else if (mode === 'remove') {
    // 批量移出：从勾选的策略组中移出选中节点
    if (targetGroups.length > 0) {
      const targetSet = new Set(targetGroups)
      const nodeSet = new Set(nodeNames)
      editorGroups.value.forEach(g => {
        if (targetSet.has(g.name)) {
          if (g.proxies) {
            g.proxies = g.proxies.filter(n => !nodeSet.has(n))
          }
        }
      })
    }
  }

  editSelectedNodesModalVisible.value = false
  if (isSingle) {
    ElMessage.success(`已成功更新节点「${nodeNames[0]}」的订阅源与策略组配置`)
  } else {
    ElMessage.success(`已成功批量更新 ${nodeNames.length} 个节点的订阅源与策略组配置`)
  }
}

const filteredEditorGroups = computed(() => {
  const q = groupSearchQuery.value.trim().toLowerCase()
  if (!q) return editorGroups.value
  return editorGroups.value.filter(g => (g.name || '').toLowerCase().includes(q) || (g.type || '').toLowerCase().includes(q))
})

// 获取节点的订阅源名称
const getNodeSubSource = (node) => {
  if (!node) return '自建节点'
  const explicit = String(node.sub_source || node.source || node.subscription || node.sub_name || '').trim()

  // 1. 如果已记录绑定到常用源的名称（非自建/外部/内置），直接返回所绑定的订阅源名称
  if (explicit && explicit !== '自建节点' && explicit !== '外部订阅' && explicit !== '母本内置') {
    return explicit
  }

  // 2. 补全或平滑兼容历史节点：按常用源进行智能识别与绑定
  const server = String(node.server || '').trim().toLowerCase()
  const name = String(node.name || '').trim().toLowerCase()
  const sni = String(node.sni || node.servername || node.host || '').trim().toLowerCase()
  const loc = getNodeLocation(node, ipLocationMap.value)
  const locText = String(loc.text || '').toLowerCase()

  for (const src of savedSources.value) {
    if (!src || !src.name) continue
    const sName = src.name.trim()
    const sNameLower = sName.toLowerCase()
    const sUrl = String(src.url || '').trim().toLowerCase()

    let sDomain = ''
    try {
      if (sUrl.startsWith('http')) sDomain = new URL(sUrl).hostname.toLowerCase()
    } catch (e) {}
    const domainKeyword = sDomain ? sDomain.replace(/^(cdn\d*|api|sub|client|www)\./, '').split('.')[0] : ''

    if (sDomain && (server.includes(sDomain) || sni.includes(sDomain))) return sName
    if (domainKeyword && domainKeyword.length >= 3 && (server.includes(domainKeyword) || sni.includes(domainKeyword))) return sName
    if (sNameLower.length >= 2 && (server.includes(sNameLower) || sni.includes(sNameLower) || name.includes(sNameLower))) return sName
    if (domainKeyword && domainKeyword.length >= 3 && name.includes(domainKeyword)) return sName

    if (sNameLower.includes('cloudf') || sNameLower === 'cf' || sNameLower.includes('cf优选')) {
      if (
        name.includes('cf') ||
        name.includes('cloudf') ||
        locText.includes('cloudflare') ||
        server.startsWith('104.16.') || server.startsWith('104.17.') ||
        server.startsWith('104.18.') || server.startsWith('104.19.') ||
        server.startsWith('104.20.') || server.startsWith('104.21.') ||
        server.startsWith('172.64.') || server.startsWith('172.65.') ||
        server.startsWith('172.66.') || server.startsWith('172.67.') ||
        server.startsWith('162.159.') || server.startsWith('198.41.') ||
        server.startsWith('108.162.')
      ) {
        return sName
      }
    }
    if (sNameLower.includes('飞鸟') || sNameLower.includes('feiniao')) {
      if (
        name.includes('飞鸟') ||
        server.includes('344211') ||
        server.includes('459292') ||
        server.includes('130239') ||
        server.includes('908970') ||
        server.includes('xyz')
      ) {
        return sName
      }
    }
  }

  if (server.includes('lemjoo') || explicit === '自建节点') {
    return '自建节点'
  }
  if (explicit === '外部订阅') {
    return '外部订阅'
  }
  return '自建节点'
}

// 当前选中的订阅源筛选页签（默认 'ALL' 全部）
const activeProxySourceTab = ref('ALL')

// 根据母本内节点拥有的订阅源名称，自动生成页签列表，第一项固定为【全部】
const availableProxySourceTabs = computed(() => {
  const tabs = [
    {
      label: '全部',
      value: 'ALL',
      count: editorProxies.value.length,
      isMismatchTab: false
    }
  ]

  const map = new Map()
  let mismatchCount = 0
  for (const node of editorProxies.value) {
    const src = getNodeSubSource(node)
    map.set(src, (map.get(src) || 0) + 1)
    if (getNodeLocation(node, ipLocationMap.value).mismatch) {
      mismatchCount++
    }
  }

  for (const [srcName, count] of map.entries()) {
    tabs.push({
      label: srcName,
      value: srcName,
      count,
      isMismatchTab: false
    })
  }

  if (mismatchCount > 0) {
    tabs.push({
      label: '名实不符',
      value: '__MISMATCH__',
      count: mismatchCount,
      isMismatchTab: true
    })
  }

  return tabs
})

// 切换页签时清空多选状态
watch(activeProxySourceTab, () => {
  selectedEditorNodeNames.value = []
})

// 若当前选中页签因删除节点等原因消失，自动重置为 'ALL' 全部
watch(availableProxySourceTabs, (tabs) => {
  if (activeProxySourceTab.value !== 'ALL') {
    const exists = tabs.some(t => t.value === activeProxySourceTab.value)
    if (!exists) {
      activeProxySourceTab.value = 'ALL'
    }
  }
})

// 当前选定页签下的所有节点
const currentTabProxies = computed(() => {
  if (activeProxySourceTab.value === 'ALL') {
    return editorProxies.value
  }
  if (activeProxySourceTab.value === '__MISMATCH__') {
    return editorProxies.value.filter(node => getNodeLocation(node, ipLocationMap.value).mismatch)
  }
  return editorProxies.value.filter(node => getNodeSubSource(node) === activeProxySourceTab.value)
})

const probingEditorCountries = ref(false)

const handleProbeEditorRealCountries = async () => {
  if (probingEditorCountries.value) return
  let targets = []
  if (selectedEditorNodeNames.value.length > 0) {
    const nameSet = new Set(selectedEditorNodeNames.value)
    targets = editorProxies.value.filter(p => nameSet.has(p.name))
  } else {
    targets = filteredEditorProxies.value
  }
  if (targets.length === 0) {
    ElMessage.warning('当前没有可探测的节点')
    return
  }

  probingEditorCountries.value = true
  try {
    const idxMap = new Map()
    const payload = targets.map((p, i) => {
      const pid = `ep_${i}`
      idxMap.set(pid, p)
      return { id: pid, raw: p }
    })
    const res = await api.probeNodeCountries(payload, 4.5)
    const map = res.data?.results || {}
    let updated = 0
    let mismatchNum = 0

    for (const [pid, node] of idxMap.entries()) {
      const info = map[pid]
      if (info && info.real_country_code) {
        node.real_country_code = info.real_country_code
        node.real_ip = info.real_ip || ''
        node.probe_failed = false
        updated++
        const loc = getNodeLocation(node, ipLocationMap.value)
        if (loc.mismatch) mismatchNum++
      } else if (!node.real_country_code) {
        node.probe_failed = true
      }
    }

    if (updated > 0) {
      const extra = mismatchNum > 0 ? `，发现 ${mismatchNum} 个名实不符节点` : ''
      ElMessage.success(`实测完成：已确认 ${updated}/${targets.length} 个节点的真实落地国家${extra}`)
    } else {
      ElMessage.info('探测完成，目标节点暂未返回落地国家信息（可能屏蔽了探测地址或节点超时）')
    }
  } catch (err) {
    ElMessage.error('实测落地国家失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    probingEditorCountries.value = false
  }
}

const handleFixEditorMismatchNodes = () => {
  const targets = editorProxies.value.filter(node => getNodeLocation(node, ipLocationMap.value).mismatch)
  if (targets.length === 0) {
    ElMessage.info('当前没有需要修正的名实不符节点')
    return
  }

  const usedNames = new Set(editorProxies.value.map(p => p.name))
  let fixedCount = 0

  targets.forEach(node => {
    const loc = getNodeLocation(node, ipLocationMap.value)
    if (!loc.mismatch) return
    const oldName = node.name
    let newName = correctNodeNameToRealCountry(oldName, loc)
    if (!newName || newName === oldName) return

    // 防止重名冲突
    if (usedNames.has(newName)) {
      let suffix = 2
      while (usedNames.has(`${newName}-${suffix}`)) {
        suffix++
      }
      newName = `${newName}-${suffix}`
    }

    usedNames.delete(oldName)
    usedNames.add(newName)
    node.name = newName

    // 同步更新所有策略组中对该节点的引用
    editorGroups.value.forEach(g => {
      if (Array.isArray(g.proxies) && g.proxies.includes(oldName)) {
        const replaced = g.proxies.map(pName => (pName === oldName ? newName : pName))
        g.proxies = Array.from(new Set(replaced))
      }
    })

    // 同步更新多选状态
    const selIdx = selectedEditorNodeNames.value.indexOf(oldName)
    if (selIdx !== -1) {
      selectedEditorNodeNames.value[selIdx] = newName
    }

    fixedCount++
  })

  if (fixedCount > 0) {
    activeProxySourceTab.value = 'ALL'
    ElMessage.success(`已修正并归类 ${fixedCount} 个节点，并同步更新策略组引用（请点击「保存更改」写入母本）`)
  }
}

// 在当前页签节点基础上按搜索词过滤
const filteredEditorProxies = computed(() => {
  const baseList = currentTabProxies.value
  const q = proxySearchQuery.value.trim().toLowerCase()
  if (!q) return baseList
  return baseList.filter(p => {
    const loc = getNodeLocation(p, ipLocationMap.value)
    return (
      (p.name || '').toLowerCase().includes(q) ||
      (p.type || '').toLowerCase().includes(q) ||
      String(p.server || '').toLowerCase().includes(q) ||
      String(p.port || '').includes(q) ||
      String(p.ports || '').includes(q) ||
      (loc.text && loc.text.toLowerCase().includes(q)) ||
      (loc.flag && loc.flag.includes(q))
    )
  })
})

const handleClearCurrentTabProxies = () => {
  if (activeProxySourceTab.value === 'ALL') {
    handleClearAllProxies()
    return
  }
  const tabName = activeProxySourceTab.value
  const toDelete = new Set(currentTabProxies.value.map(p => p.name))
  const deleteCount = toDelete.size
  if (deleteCount === 0) return

  editorProxies.value = editorProxies.value.filter(p => !toDelete.has(p.name))

  editorGroups.value.forEach(g => {
    if (g.proxies) {
      g.proxies = g.proxies.filter(p => !toDelete.has(p))
    }
  })

  activeProxySourceTab.value = 'ALL'
  selectedEditorNodeNames.value = []
  ElMessage.success(`已清空【${tabName}】下的 ${deleteCount} 个节点`)
}

// 代理节点类型映射表（快速查询协议用于渲染标签）
const proxyTypeMap = computed(() => {
  const map = new Map()
  for (const p of editorProxies.value) {
    if (p && p.name) {
      map.set(p.name, p.type || 'proxy')
    }
  }
  return map
})

const getMemberType = (name) => {
  if (name === 'DIRECT') return 'direct'
  if (name === 'REJECT') return 'reject'
  if (editorGroups.value.some(g => g.name === name)) return 'group'
  return proxyTypeMap.value.get(name) || 'node'
}

// 策略组内节点拖拽排序状态
const dragGroupIndex = ref(null)
const dragNodeIndex = ref(null)
const dropTargetNodeIndex = ref(null)

// 策略组卡片与节点整卡拖拽排序（含滚轮滚动与边缘自动滚屏）
const groupsGridRef = ref(null)
const dragGroupCardIdx = ref(null)
const dropTargetGroupCardIdx = ref(null)

let autoScrollRaf = null
let autoScrollSpeed = 0
let autoScrollContainer = null
let lastDragClientX = 0
let lastDragClientY = 0

const performAutoScroll = () => {
  if (!autoScrollContainer || autoScrollSpeed === 0) {
    if (autoScrollRaf) {
      cancelAnimationFrame(autoScrollRaf)
      autoScrollRaf = null
    }
    return
  }
  autoScrollContainer.scrollTop += autoScrollSpeed

  // 当鼠标静止悬停在容器边缘、而滚动条在自动滚动时，实时计算当前悬停卡片更新放置目标
  if (dragGroupCardIdx.value !== null && lastDragClientX && lastDragClientY) {
    const elem = document.elementFromPoint(lastDragClientX, lastDragClientY)
    const cardElem = elem?.closest('.z-group-card')
    if (cardElem && cardElem.dataset && cardElem.dataset.groupIndex !== undefined) {
      dropTargetGroupCardIdx.value = parseInt(cardElem.dataset.groupIndex, 10)
    }
  }

  autoScrollRaf = requestAnimationFrame(performAutoScroll)
}

const checkEdgeAutoScroll = (e, container) => {
  if (!container) return
  const rect = container.getBoundingClientRect()
  const edgeZone = 90 // 触发自动滚动的边缘距离 (px)
  const mouseY = e.clientY

  if (mouseY >= rect.top - 40 && mouseY <= rect.top + edgeZone) {
    // 靠近顶部边缘：向上滚动
    const dist = Math.max(0, rect.top + edgeZone - mouseY)
    const ratio = Math.min(1, dist / edgeZone)
    autoScrollSpeed = -Math.round(ratio * 20 + 4)
    autoScrollContainer = container
    if (!autoScrollRaf) {
      autoScrollRaf = requestAnimationFrame(performAutoScroll)
    }
  } else if (mouseY >= rect.bottom - edgeZone && mouseY <= rect.bottom + 40) {
    // 靠近底部边缘：向下滚动
    const dist = Math.max(0, mouseY - (rect.bottom - edgeZone))
    const ratio = Math.min(1, dist / edgeZone)
    autoScrollSpeed = Math.round(ratio * 20 + 4)
    autoScrollContainer = container
    if (!autoScrollRaf) {
      autoScrollRaf = requestAnimationFrame(performAutoScroll)
    }
  } else {
    // 位于安全区域：停止边缘自动滚动
    autoScrollSpeed = 0
    if (autoScrollRaf) {
      cancelAnimationFrame(autoScrollRaf)
      autoScrollRaf = null
    }
  }
}

const stopAutoScroll = () => {
  autoScrollSpeed = 0
  autoScrollContainer = null
  if (autoScrollRaf) {
    cancelAnimationFrame(autoScrollRaf)
    autoScrollRaf = null
  }
}

const handleDragWheel = (e) => {
  if (dragGroupCardIdx.value === null && dragGroupIndex.value === null) return

  // 1. 拖拽策略组卡片时：鼠标滚轮直接滚动策略组网格容器
  if (dragGroupCardIdx.value !== null) {
    const grid = groupsGridRef.value || document.querySelector('.zashboard-groups-grid')
    if (grid) {
      grid.scrollTop += e.deltaY
      if (e.cancelable) e.preventDefault()
    }
    return
  }

  // 2. 拖拽节点 Chip 时：如果鼠标悬停在组内 chip 容器上且内容溢出则滚 chip 容器，否则滚动策略组网格
  if (dragGroupIndex.value !== null) {
    const elem = document.elementFromPoint(e.clientX, e.clientY)
    const chipsBox = elem?.closest('.z-card-chips-container')
    if (chipsBox && chipsBox.scrollHeight > chipsBox.clientHeight) {
      chipsBox.scrollTop += e.deltaY
      if (e.cancelable) e.preventDefault()
    } else {
      const grid = groupsGridRef.value || document.querySelector('.zashboard-groups-grid')
      if (grid) {
        grid.scrollTop += e.deltaY
        if (e.cancelable) e.preventDefault()
      }
    }
  }
}

const startDragScrollTracking = () => {
  window.addEventListener('wheel', handleDragWheel, { passive: false, capture: true })
  document.addEventListener('wheel', handleDragWheel, { passive: false, capture: true })
}

const stopDragScrollTracking = () => {
  stopAutoScroll()
  window.removeEventListener('wheel', handleDragWheel, { capture: true })
  document.removeEventListener('wheel', handleDragWheel, { capture: true })
}

const handleGroupCardDragStart = (e, gIdx) => {
  if (dragGroupIndex.value !== null) return
  dragGroupCardIdx.value = gIdx
  e.dataTransfer.effectAllowed = 'move'
  e.dataTransfer.setData('text/plain', 'card_' + gIdx)
  startDragScrollTracking()
}

const handleGroupCardDragOver = (e, gIdx) => {
  if (dragGroupIndex.value !== null) {
    if (groupsGridRef.value) {
      checkEdgeAutoScroll(e, groupsGridRef.value)
    }
    return
  }
  if (dragGroupCardIdx.value === null) return
  e.preventDefault()
  e.dataTransfer.dropEffect = 'move'
  dropTargetGroupCardIdx.value = gIdx
  lastDragClientX = e.clientX
  lastDragClientY = e.clientY
  if (groupsGridRef.value) {
    checkEdgeAutoScroll(e, groupsGridRef.value)
  }
}

const handleGroupsGridDragOver = (e) => {
  if (dragGroupCardIdx.value !== null || dragGroupIndex.value !== null) {
    e.preventDefault()
    e.dataTransfer.dropEffect = 'move'
    lastDragClientX = e.clientX
    lastDragClientY = e.clientY
    if (groupsGridRef.value) {
      checkEdgeAutoScroll(e, groupsGridRef.value)
    }
  }
}

const handleGroupsGridDrop = (e) => {
  if (dragGroupIndex.value !== null) return
  e.preventDefault()
  if (dragGroupCardIdx.value !== null) {
    const fromGIdx = dragGroupCardIdx.value
    const fromGrp = filteredEditorGroups.value[fromGIdx]
    if (fromGrp) {
      const realFromIdx = editorGroups.value.findIndex(g => g.name === fromGrp.name)
      if (realFromIdx !== -1) {
        const moved = editorGroups.value.splice(realFromIdx, 1)[0]
        editorGroups.value.push(moved)
      }
    }
    handleGroupCardDragEnd()
  }
}

const handleGroupCardDragLeave = () => {
  // 保持 target
}

const handleGroupCardDrop = (e, targetGIdx) => {
  if (dragGroupIndex.value !== null) return
  e.preventDefault()
  const fromGIdx = dragGroupCardIdx.value
  if (fromGIdx === null || fromGIdx === targetGIdx) {
    handleGroupCardDragEnd()
    return
  }
  const fromGrp = filteredEditorGroups.value[fromGIdx]
  const targetGrp = filteredEditorGroups.value[targetGIdx]
  if (fromGrp && targetGrp) {
    const realFromIdx = editorGroups.value.findIndex(g => g.name === fromGrp.name)
    const realTargetIdx = editorGroups.value.findIndex(g => g.name === targetGrp.name)
    if (realFromIdx !== -1 && realTargetIdx !== -1 && realFromIdx !== realTargetIdx) {
      const moved = editorGroups.value.splice(realFromIdx, 1)[0]
      editorGroups.value.splice(realTargetIdx, 0, moved)
    }
  }
  handleGroupCardDragEnd()
}

const handleGroupCardDragEnd = () => {
  dragGroupCardIdx.value = null
  dropTargetGroupCardIdx.value = null
  stopDragScrollTracking()
}

const handleGroupNodeDragStart = (e, gIdx, pIdx) => {
  e.stopPropagation()
  dragGroupIndex.value = gIdx
  dragNodeIndex.value = pIdx
  e.dataTransfer.effectAllowed = 'move'
  e.dataTransfer.setData('text/plain', String(pIdx))
  startDragScrollTracking()
}

const handleGroupNodeDragOver = (e, gIdx, pIdx) => {
  if (dragGroupIndex.value !== gIdx) return
  e.dataTransfer.dropEffect = 'move'
  dropTargetNodeIndex.value = pIdx
  lastDragClientX = e.clientX
  lastDragClientY = e.clientY
  if (groupsGridRef.value) {
    checkEdgeAutoScroll(e, groupsGridRef.value)
  }
}

const handleGroupNodeDragLeave = () => {
  // 保持当前 target
}

const handleGroupNodeDrop = (e, gIdx, targetIdx) => {
  e.preventDefault()
  if (dragGroupIndex.value === null || dragGroupIndex.value !== gIdx) {
    handleGroupNodeDragEnd()
    return
  }
  const fromIdx = dragNodeIndex.value
  if (fromIdx === null || fromIdx === targetIdx) {
    handleGroupNodeDragEnd()
    return
  }
  const grp = filteredEditorGroups.value[gIdx]
  if (grp && grp.proxies) {
    const item = grp.proxies.splice(fromIdx, 1)[0]
    grp.proxies.splice(targetIdx, 0, item)
  }
  handleGroupNodeDragEnd()
}

const handleGroupContainerDrop = (e, grp, gIdx) => {
  e.preventDefault()
  if (dragGroupIndex.value === null || dragGroupIndex.value !== gIdx) {
    handleGroupNodeDragEnd()
    return
  }
  const fromIdx = dragNodeIndex.value
  if (fromIdx !== null && grp && grp.proxies && fromIdx < grp.proxies.length - 1) {
    const item = grp.proxies.splice(fromIdx, 1)[0]
    grp.proxies.push(item)
  }
  handleGroupNodeDragEnd()
}

const handleGroupNodeDragEnd = () => {
  dragGroupIndex.value = null
  dragNodeIndex.value = null
  dropTargetNodeIndex.value = null
  stopDragScrollTracking()
}

const removeNodeFromGroup = (grp, pIdx) => {
  if (!grp || !grp.proxies) return
  const removed = grp.proxies.splice(pIdx, 1)[0]
  ElMessage.info(`已将「${removed}」从策略组移除`)
}

// 编辑策略组属性弹窗状态
const editGroupModalVisible = ref(false)
const editingGroupTarget = ref(null)
const editingGroupForm = ref({ name: '', type: 'select', url: '', interval: 300, tolerance: 50 })
const editGroupRuleType = ref('DOMAIN-SUFFIX')
const editGroupRulePayload = ref('')

const currentGroupRules = computed(() => {
  if (!editingGroupTarget.value) return []
  const groupName = editingGroupTarget.value.name
  const list = []
  editorRules.value.forEach((r, idx) => {
    if (typeof r !== 'string') return
    const parts = r.split(',').map(s => s.trim())
    if (parts.length >= 3 && parts[2] === groupName) {
      list.push({
        index: idx,
        type: parts[0],
        payload: parts[1],
        policy: parts[2],
        raw: r
      })
    }
  })
  return list
})

const addRuleToCurrentGroup = () => {
  const payload = editGroupRulePayload.value.trim()
  if (!payload) {
    ElMessage.warning('请输入规则内容 (例如: google.com 或 openai)')
    return
  }
  if (!editingGroupTarget.value) return
  const currentGroupName = editingGroupTarget.value.name
  const type = editGroupRuleType.value

  // 1. 检查是否在当前策略组已存在
  const existsInCurrent = editorRules.value.some(r => {
    if (typeof r !== 'string') return false
    const parts = r.split(',').map(s => s.trim())
    return parts.length >= 3 &&
           parts[0].toUpperCase() === type.toUpperCase() &&
           parts[1].toLowerCase() === payload.toLowerCase() &&
           parts[2] === currentGroupName
  })
  if (existsInCurrent) {
    ElMessage.warning(`规则「${type},${payload}」已存在于当前策略组中`)
    return
  }

  // 2. 检查是否在其他策略组中存在
  const conflictRules = []
  editorRules.value.forEach((r, idx) => {
    if (typeof r !== 'string') return
    const parts = r.split(',').map(s => s.trim())
    if (parts.length >= 3 &&
        parts[0].toUpperCase() === type.toUpperCase() &&
        parts[1].toLowerCase() === payload.toLowerCase() &&
        parts[2] !== currentGroupName) {
      conflictRules.push({ index: idx, group: parts[2], raw: r })
    }
  })

  const doInsertCurrentRule = () => {
    const ruleStr = `${type},${payload},${currentGroupName}`
    const matchIdx = editorRules.value.findIndex(item => {
      const p = String(item).split(',')[0].trim().toUpperCase()
      return p === 'MATCH' || p === 'GEOIP'
    })
    if (matchIdx !== -1) {
      editorRules.value.splice(matchIdx, 0, ruleStr)
    } else {
      editorRules.value.push(ruleStr)
    }
    editGroupRulePayload.value = ''
    ElMessage.success(`已添加规则: ${ruleStr}`)
  }

  if (conflictRules.length > 0) {
    const otherGroups = [...new Set(conflictRules.map(c => c.group))].join('、')
    ElMessageBox.confirm(
      `规则「${type},${payload}」已存在于策略组「${otherGroups}」中，是否从原策略组删除并转入当前策略组「${currentGroupName}」？`,
      '规则冲突提示',
      {
        confirmButtonText: '删除原规则并转入',
        cancelButtonText: '取消',
        type: 'warning'
      }
    ).then(() => {
      // 从原策略组删除冲突规则
      editorRules.value = editorRules.value.filter(r => {
        if (typeof r !== 'string') return true
        const p = r.split(',').map(s => s.trim())
        return !(p.length >= 3 &&
                 p[0].toUpperCase() === type.toUpperCase() &&
                 p[1].toLowerCase() === payload.toLowerCase() &&
                 p[2] !== currentGroupName)
      })
      doInsertCurrentRule()
    }).catch(() => {
      ElMessage.info('已取消添加')
    })
  } else {
    doInsertCurrentRule()
  }
}

const deleteGroupRule = (ruleIndex) => {
  if (ruleIndex >= 0 && ruleIndex < editorRules.value.length) {
    const removed = editorRules.value.splice(ruleIndex, 1)[0]
    ElMessage.info(`已移除规则: ${removed}`)
  }
}

const openEditGroupModal = (grp) => {
  editingGroupTarget.value = grp
  editingGroupForm.value = {
    name: grp.name || '',
    type: grp.type || 'select',
    url: grp.url || 'http://cp.cloudflare.com/generate_204',
    interval: grp.interval || 300,
    tolerance: grp.tolerance || 50
  }
  editGroupRuleType.value = 'DOMAIN-SUFFIX'
  editGroupRulePayload.value = ''
  editGroupModalVisible.value = true
}

const confirmSaveGroupEdit = () => {
  const f = editingGroupForm.value
  const target = editingGroupTarget.value
  if (!target) return
  const oldName = target.name
  const newName = f.name.trim()
  if (!newName) {
    ElMessage.warning('策略组名称不能为空')
    return
  }
  if (oldName !== newName && editorGroups.value.some(g => g.name === newName)) {
    ElMessage.warning('策略组名称已存在')
    return
  }
  target.name = newName
  target.type = f.type
  if (f.type !== 'select') {
    target.url = f.url || 'http://cp.cloudflare.com/generate_204'
    target.interval = f.interval || 300
    target.tolerance = f.tolerance || 50
  } else {
    delete target.url
    delete target.interval
    delete target.tolerance
  }
  if (oldName !== newName) {
    editorGroups.value.forEach(g => {
      if (g.proxies) {
        g.proxies = g.proxies.map(p => (p === oldName ? newName : p))
      }
    })
    // 同步更新规则中的策略组名称
    if (editorRules.value && editorRules.value.length > 0) {
      editorRules.value = editorRules.value.map(ruleStr => {
        if (typeof ruleStr !== 'string') return ruleStr
        const parts = ruleStr.split(',').map(s => s.trim())
        if (parts.length >= 3 && parts[2] === oldName) {
          parts[2] = newName
          return parts.join(',')
        }
        return ruleStr
      })
    }
  }
  editGroupModalVisible.value = false
  ElMessage.success(`策略组「${newName}」已更新`)
}

// 向指定策略组添加节点弹窗状态
const addNodesModalVisible = ref(false)
const targetGroupForAdding = ref(null)
const addNodesSearchQuery = ref('')
const selectedNodesToAdd = ref([])

const openAddNodesToGroup = (grp) => {
  targetGroupForAdding.value = grp
  selectedNodesToAdd.value = []
  addNodesSearchQuery.value = ''
  addNodesModalVisible.value = true
}

const isItemInTargetGroup = (itemName) => {
  if (!targetGroupForAdding.value || !targetGroupForAdding.value.proxies) return false
  return targetGroupForAdding.value.proxies.includes(itemName)
}

const candidateGroupsList = computed(() => {
  if (!targetGroupForAdding.value) return []
  const currentName = targetGroupForAdding.value.name
  return editorGroups.value.filter(g => g.name !== currentName)
})

const filteredCandidatesProxies = computed(() => {
  const q = addNodesSearchQuery.value.trim().toLowerCase()
  if (!q) return editorProxies.value
  return editorProxies.value.filter(p =>
    (p.name || '').toLowerCase().includes(q) ||
    (p.type || '').toLowerCase().includes(q) ||
    String(p.server || '').toLowerCase().includes(q)
  )
})

const selectAllProxiesToAdd = () => {
  const currentSet = new Set(targetGroupForAdding.value?.proxies || [])
  const newSelected = new Set(selectedNodesToAdd.value)
  for (const p of filteredCandidatesProxies.value) {
    if (!currentSet.has(p.name)) {
      newSelected.add(p.name)
    }
  }
  selectedNodesToAdd.value = Array.from(newSelected)
}

const selectDirectRejectToAdd = () => {
  const currentSet = new Set(targetGroupForAdding.value?.proxies || [])
  const newSelected = new Set(selectedNodesToAdd.value)
  if (!currentSet.has('DIRECT')) newSelected.add('DIRECT')
  if (!currentSet.has('REJECT')) newSelected.add('REJECT')
  selectedNodesToAdd.value = Array.from(newSelected)
}

const confirmAddNodesToGroup = () => {
  const grp = targetGroupForAdding.value
  if (!grp) return
  if (!grp.proxies) grp.proxies = []
  const set = new Set(grp.proxies)
  let count = 0
  for (const item of selectedNodesToAdd.value) {
    if (!set.has(item)) {
      grp.proxies.push(item)
      set.add(item)
      count++
    }
  }
  addNodesModalVisible.value = false
  ElMessage.success(`成功向「${grp.name}」添加 ${count} 个节点`)
}


const backupDrawerVisible = ref(false)
const backupProfileName = ref('')
const backupsList = ref([])

const loadTestUrls = async () => {
  try {
    const res = await api.getTestUrls()
    testUrlsList.value = res.data.list || []
    if (!activeTestUrl.value && res.data.default_url) {
      activeTestUrl.value = res.data.default_url
    }
  } catch (err) {
    console.error('加载测速接口列表失败', err)
  }
}

const handleTestUrlChange = async (url) => {
  activeTestUrl.value = url
  if (currentProfile.value) {
    try {
      await api.updateProfileTestUrl(currentProfile.value, url)
      ElMessage.success('已切换测速接口为: ' + (testUrlsList.value.find(i => i.url === url)?.name || url))
    } catch (e) {
      console.error(e)
    }
  }
}

const systemInfo = ref({ lan_ip: '', port: 8080, lan_url: '', local_url: '' })

const loadSystemInfo = async () => {
  try {
    const res = await api.getSystemInfo()
    systemInfo.value = res.data
  } catch (err) {
    console.error('加载系统局域网信息失败', err)
  }
}

const copyLanUrl = async () => {
  if (!systemInfo.value.lan_url) return
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(systemInfo.value.lan_url)
      ElMessage.success(`已复制局域网访问地址: ${systemInfo.value.lan_url}`)
      return
    }
  } catch (e) {}
  ElMessage.info(`局域网访问地址: ${systemInfo.value.lan_url}`)
}

const initAppContent = async () => {
  await Promise.allSettled([
    loadSystemInfo(),
    loadTestUrls(),
    loadProfiles(),
    loadSources()
  ])
}

onMounted(async () => {
  await checkAuthStatus()
  if (!authStatus.value.auth_required || authStatus.value.logged_in) {
    await initAppContent()
  }
})

const loadProfiles = async () => {
  try {
    const res = await api.getProfiles()
    profileList.value = res.data
    if (profileList.value.length > 0 && !currentProfile.value) {
      const pref = profileList.value.find(p => p.name.includes('母本模板'))
      currentProfile.value = pref ? pref.name : profileList.value[0].name
      await loadProfileDetail(currentProfile.value)
    }
  } catch (err) {
    ElMessage.error('加载母本列表失败: ' + (err.response?.data?.detail || err.message))
  }
}

const currentMasterProxyNames = ref(new Set())
const currentMasterProxyIdentities = ref(new Set())

const loadProfileDetail = async (name) => {
  try {
    const res = await api.getProfileDetail(name)
    const data = res.data?.summary || res.data || {}
    currentGroups.value = data.groups || []
    currentProxyCount.value = data.proxy_count || 0
    currentMasterProxyNames.value = new Set(data.proxy_names || [])
    currentMasterProxyIdentities.value = new Set(data.proxy_identities || [])
    if (data.test_url) {
      activeTestUrl.value = data.test_url
    }
    loadSavedGroupSelection()
    // 若当前已有提取出的节点列表，重新校准一次已导入标记与统计数
    if (fetchedNodes.value && fetchedNodes.value.length) {
      formatNodesListNames(fetchedNodes.value)
    }
  } catch (err) {
    ElMessage.error('加载母本详情失败')
  }
}

// 格式化提取后的节点列表名称（补全国旗代码/汉化2位大写代码）
const formatNodesListNames = (nodes) => {
  if (!nodes || !nodes.length) return
  const masterNames = currentMasterProxyNames.value
  const masterIdents = currentMasterProxyIdentities.value
  let existCount = 0
  let nCount = 0

  nodes.forEach(n => {
    if (!n) return
    const curName = n.name || n.raw?.name || ''
    const formatted = formatNodeNameWithFlag(curName, n, ipLocationMap.value)
    if (formatted && formatted !== curName) {
      n.name = formatted
      if (n.raw) {
        n.raw.name = formatted
      }
    }
    // 优先基于不变的节点信息元素(协议+服务器地址+端口+凭证)判断是否已导入
    const ident = getNodeIdentityKey(n)
    if (ident && masterIdents && masterIdents.size > 0) {
      n.is_existing = masterIdents.has(ident)
    } else if (n.identity && masterIdents && masterIdents.size > 0) {
      n.is_existing = masterIdents.has(n.identity)
    } else if (masterNames && masterNames.size > 0) {
      n.is_existing = masterNames.has(n.name)
    }
    if (n.is_existing) {
      existCount++
    } else {
      nCount++
    }
  })

  if ((masterIdents && masterIdents.size > 0) || (masterNames && masterNames.size > 0)) {
    existingCount.value = existCount
    newCount.value = nCount
  }
}

const handleProfileChange = async (val) => {
  await loadProfileDetail(val)
}

const loadSources = async () => {
  try {
    const res = await api.getSources()
    savedSources.value = res.data
  } catch (err) {
    console.error('加载常用源失败', err)
  }
}

const applyQuickSource = (id) => {
  selectedSourceId.value = id || ''
  const item = savedSources.value.find(s => s.id === id)
  if (item) {
    fetchUrl.value = item.url
  }
}

// 自动检测输入链接是否匹配已保存的常用源
watch(fetchUrl, (newVal) => {
  const clean = (newVal || '').trim()
  if (!clean) {
    selectedSourceId.value = ''
    return
  }
  const norm = clean.toLowerCase().replace(/\/+$/, '')
  const exact = savedSources.value.find(s => s.url && s.url.trim().toLowerCase().replace(/\/+$/, '') === norm)
  if (exact) {
    selectedSourceId.value = exact.id
  } else {
    try {
      const uHost = new URL(clean).hostname.toLowerCase()
      const hostMatch = savedSources.value.find(s => {
        try { return s.url && new URL(s.url).hostname.toLowerCase() === uHost } catch (e) { return false }
      })
      if (hostMatch) {
        selectedSourceId.value = hostMatch.id
      }
    } catch (e) {}
  }
})

// 获取当前提取操作所绑定的常用源名称（若使用常用源提取，严格记录绑定到该常用源名称）
const getActiveExtractSource = () => {
  if (selectedSourceId.value) {
    const s = savedSources.value.find(item => item.id === selectedSourceId.value)
    if (s && s.name && s.name.trim()) return s.name.trim()
  }
  const clean = (fetchUrl.value || '').trim()
  if (clean) {
    const norm = clean.toLowerCase().replace(/\/+$/, '')
    const exact = savedSources.value.find(s => s.url && s.url.trim().toLowerCase().replace(/\/+$/, '') === norm)
    if (exact && exact.name && exact.name.trim()) return exact.name.trim()

    try {
      const uHost = new URL(clean).hostname.toLowerCase()
      for (const s of savedSources.value) {
        if (!s.url) continue
        try {
          const sHost = new URL(s.url).hostname.toLowerCase()
          if (sHost === uHost) {
            if (s.name && s.name.trim()) return s.name.trim()
          }
        } catch (e) {}
      }
    } catch (e) {}
  }
  return ''
}

const pasteFromClipboard = async () => {
  try {
    if (navigator.clipboard && navigator.clipboard.readText) {
      const text = await navigator.clipboard.readText()
      if (text && text.trim()) {
        fetchUrl.value = text.trim()
        ElMessage.success('已自动粘贴剪贴板链接')
        return
      }
    }
    ElMessage.warning('剪贴板为空或未授权')
  } catch (err) {
    ElMessage.warning('无法自动读取，请使用快捷键 Ctrl+V 粘贴')
  }
}

const handleFetchNodes = async () => {
  if (!fetchUrl.value.trim()) {
    ElMessage.warning('请输入外部订阅链接')
    return
  }
  if (!currentProfile.value) {
    ElMessage.warning('请先在顶部选取母本')
    return
  }



  fetching.value = true
  fetchProgressVisible.value = true
  fetchProgressData.value = {
    percent: 10,
    step: 1,
    msg: '正在连接订阅服务器拉取配置数据...',
    total_raw: 0,
    alive_count: 0,
    filtered_count: 0,
    isDone: false,
    isError: false
  }

  fetchAbortController = new AbortController()
  currentFetchTaskId = `fetch_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
  skippingFetchTest.value = false

  try {
    const curSourceName = getActiveExtractSource()

    const response = await api.fetchNodesStream({
      url: fetchUrl.value.trim(),
      profile_name: currentProfile.value,
      source_name: curSourceName,
      filter_dead: filterDeadOption.value,
      test_url: activeTestUrl.value,
      task_id: currentFetchTaskId
    }, fetchAbortController.signal)

    if (!response.ok) {
      throw new Error("HTTP 状态码: " + response.status)
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let finalResult = null

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop()

      for (const line of lines) {
        if (!line.trim()) continue
        try {
          const evt = JSON.parse(line.trim())
          if (evt.type === 'progress') {
            fetchProgressData.value.percent = evt.percent || 10
            fetchProgressData.value.step = evt.step || 1
            fetchProgressData.value.msg = evt.msg || ''
            if (evt.total_raw != null) fetchProgressData.value.total_raw = evt.total_raw
            if (evt.alive_count != null) fetchProgressData.value.alive_count = evt.alive_count
            if (evt.filtered_count != null) fetchProgressData.value.filtered_count = evt.filtered_count
          } else if (evt.type === 'done') {
            finalResult = evt
            fetchProgressData.value.isDone = true
            fetchProgressData.value.percent = 100
            fetchProgressData.value.step = 4
            fetchProgressData.value.msg = evt.msg || '提取完成'
            fetchProgressData.value.total_raw = evt.total_raw
            fetchProgressData.value.alive_count = evt.alive_count
            fetchProgressData.value.filtered_count = evt.filtered_count
          } else if (evt.type === 'error') {
            fetchProgressData.value.isError = true
            fetchProgressData.value.msg = evt.msg || '提取失败'
          }
        } catch (e) {
          console.error('解析流事件错误:', e)
        }
      }
    }

    if (finalResult) {
      totalRawCount.value = finalResult.total_raw || 0
      filteredCount.value = finalResult.filtered_count || 0
      const nodes = finalResult.nodes || []
      // 记录提取到的节点绑定到常用源的名称
      const boundSrc = curSourceName || getActiveExtractSource()
      if (boundSrc) {
        nodes.forEach(n => {
          n.sub_source = boundSrc
          if (n.raw) {
            n.raw.sub_source = boundSrc
          }
        })
      }
      // 提取后立即格式化节点名称：若带有2位国家大写代码则汉化并前置国旗代码；若未带有国旗代码则自动补全国旗代码+空格
      formatNodesListNames(nodes)
      fetchedNodes.value = nodes
      resolveMissingLocations(fetchedNodes.value).then(() => {
        formatNodesListNames(fetchedNodes.value)
      })
      if (!existingCount.value && !newCount.value) {
        newCount.value = finalResult.new_count || 0
        existingCount.value = finalResult.existing_count || 0
      }
      currentGroups.value = finalResult.available_groups || []
      loadSavedGroupSelection()
      hasFetched.value = true
      activeNodePoolFilter.value = 'available'
      activeNodeRoleFilter.value = 'all'
      activeCountryFilter.value = 'ALL'
      selectedNodeIds.value = []

      if (fetchedNodes.value.length === 0) {
        ElMessage.warning('未提取到有效节点（可能全不可达或超时）')
      } else {
        // 提取与 URL Test 完成后 1 秒平滑自动关闭弹窗并进入卡片池
        fetchAutoCloseTimer = setTimeout(() => {
          if (fetchProgressVisible.value && fetchProgressData.value.isDone) {
            finishFetchAndCloseDialog()
          }
        }, 1100)
      }
    }
  } catch (err) {
    if (err.name === 'AbortError') return
    fetchProgressData.value.isError = true
    fetchProgressData.value.msg = err.message || '网络连接异常'
    ElMessage.error('提取失败: ' + err.message)
  } finally {
    fetching.value = false
    skippingFetchTest.value = false
    currentFetchTaskId = ''
  }
}


const sortMode = ref('delay') // 'delay' 延迟优先 | 'default' 默认排序

const setSortMode = (mode) => {
  sortMode.value = mode
}

const sortNodesList = (list, mode) => {
  const arr = [...list]
  if (mode === 'default') {
    return arr
  }
  // 延迟优先：URL Test 延迟低的排在前面，超时排在最后
  arr.sort((a, b) => {
    const aDelay = a.delay > 0 ? a.delay : 999999
    const bDelay = b.delay > 0 ? b.delay : 999999
    return aDelay - bDelay
  })
  return arr
}

// 左侧卡片筛选模式：'available' 默认显示所有可用节点 | 'all' 显示所有原始节点(包含已过滤/失效节点)
const activeNodePoolFilter = ref('available')
// 节点角色筛选：'all' 全部 | 'front' 前置/直连节点 | 'landing' 链式落地节点 (带 dialer-proxy)
const activeNodeRoleFilter = ref('all')
// 国家/地区筛选页签：'ALL' 全部 | 国家代码 (如 'TW', 'SG', 'JP', 'US', 'UN') | 'MISMATCH' 名实不符
const activeCountryFilter = ref('ALL')

const isLandingNode = (node) => {
  const raw = node?.raw || node
  return Boolean(raw && raw['dialer-proxy'] && String(raw['dialer-proxy']).trim())
}

const aliveNodesCount = computed(() => {
  return fetchedNodes.value.filter(n => !n.is_filtered && (n.delay > 0 || n.delay === -2)).length
})

const rawPoolNodes = computed(() => {
  if (activeNodePoolFilter.value === 'available') {
    return fetchedNodes.value.filter(n => !n.is_filtered && (n.delay > 0 || n.delay === -2))
  }
  return fetchedNodes.value
})

const landingNodesCount = computed(() => rawPoolNodes.value.filter(isLandingNode).length)
const frontNodesCount = computed(() => rawPoolNodes.value.length - landingNodesCount.value)
const hasLandingNodes = computed(() => landingNodesCount.value > 0)

watch(hasLandingNodes, (has) => {
  if (!has && activeNodeRoleFilter.value !== 'all') {
    activeNodeRoleFilter.value = 'all'
  }
})

const basePoolNodes = computed(() => {
  if (activeNodeRoleFilter.value === 'landing') {
    return rawPoolNodes.value.filter(isLandingNode)
  }
  if (activeNodeRoleFilter.value === 'front') {
    return rawPoolNodes.value.filter(n => !isLandingNode(n))
  }
  return rawPoolNodes.value
})

const selectedRoleSummary = computed(() => {
  const idSet = new Set(selectedNodeIds.value)
  let front = 0
  let landing = 0
  for (const n of fetchedNodes.value) {
    if (idSet.has(n.id)) {
      if (isLandingNode(n)) landing += 1
      else front += 1
    }
  }
  return { front, landing }
})

const availableCountryTabs = computed(() => {
  const list = basePoolNodes.value
  const tabs = [
    {
      code: 'ALL',
      label: '全部',
      count: list.length,
      svg: '',
      flag: '',
      isMismatchTab: false
    }
  ]

  const map = new Map()
  let mismatchCount = 0

  for (const n of list) {
    const loc = getNodeLocation(n, ipLocationMap.value)
    const code = loc.code || 'UN'
    if (loc.mismatch) {
      mismatchCount++
    }
    if (!map.has(code)) {
      // 去掉城市后缀，保证同一国家聚合到同一个页签（如 "美国 · 洛杉矶" -> "美国"）
      const cleanLabel = (loc.text || '未知区域').split('·')[0].trim()
      map.set(code, {
        code,
        label: cleanLabel,
        count: 0,
        svg: code === 'UN' ? '' : (loc.svg || ''),
        flag: loc.flag || '🌐',
        isMismatchTab: false
      })
    }
    map.get(code).count++
  }

  const countryEntries = Array.from(map.values()).sort((a, b) => {
    if (a.code === 'UN' && b.code !== 'UN') return 1
    if (b.code === 'UN' && a.code !== 'UN') return -1
    return b.count - a.count
  })

  tabs.push(...countryEntries)

  if (mismatchCount > 0) {
    tabs.push({
      code: 'MISMATCH',
      label: '名实不符',
      count: mismatchCount,
      svg: '',
      flag: '⚠️',
      isMismatchTab: true
    })
  }

  return tabs
})

watch(availableCountryTabs, (tabs) => {
  if (!tabs.some(t => t.code === activeCountryFilter.value)) {
    activeCountryFilter.value = 'ALL'
  }
})

const filteredNodes = computed(() => {
  let list = basePoolNodes.value

  // 根据国家/地区页签筛选
  if (activeCountryFilter.value === 'MISMATCH') {
    list = list.filter(n => getNodeLocation(n, ipLocationMap.value).mismatch)
  } else if (activeCountryFilter.value && activeCountryFilter.value !== 'ALL') {
    list = list.filter(n => (getNodeLocation(n, ipLocationMap.value).code || 'UN') === activeCountryFilter.value)
  }

  const kw = searchKeyword.value.trim().toLowerCase()
  if (kw) {
    list = list.filter(n => {
      const loc = getNodeLocation(n, ipLocationMap.value)
      return (
        n.name.toLowerCase().includes(kw) ||
        n.type.toLowerCase().includes(kw) ||
        (n.server && n.server.toLowerCase().includes(kw)) ||
        (loc.text && loc.text.toLowerCase().includes(kw)) ||
        (loc.flag && loc.flag.includes(kw)) ||
        (n.real_ip && n.real_ip.toLowerCase().includes(kw))
      )
    })
  }
  return sortNodesList(list, sortMode.value)
})

const probingRealCountries = ref(false)

const handleProbeRealCountries = async () => {
  if (probingRealCountries.value) return
  let targets = []
  if (selectedNodeIds.value.length > 0) {
    const idSet = new Set(selectedNodeIds.value)
    targets = fetchedNodes.value.filter(n => idSet.has(n.id) && !n.is_filtered)
  } else {
    targets = filteredNodes.value.filter(n => !n.is_filtered && n.delay > 0)
  }
  if (targets.length === 0) {
    ElMessage.warning('当前没有可探测的有效节点')
    return
  }

  probingRealCountries.value = true
  try {
    const targetIds = new Set(targets.map(n => n.id))
    const payload = targets.map(n => ({ id: n.id, raw: n.raw || n }))
    const res = await api.probeNodeCountries(payload, 4.5)
    const map = res.data?.results || {}
    let updated = 0
    let mismatchNum = 0

    fetchedNodes.value.forEach(n => {
      if (!targetIds.has(n.id)) return
      const info = map[n.id]
      if (info && info.real_country_code) {
        n.real_country_code = info.real_country_code
        n.real_ip = info.real_ip || ''
        n.probe_failed = false
        if (n.raw) {
          n.raw.real_country_code = info.real_country_code
          n.raw.real_ip = info.real_ip || ''
        }
        updated++
        const loc = getNodeLocation(n, ipLocationMap.value)
        if (loc.mismatch) mismatchNum++
      } else if (!n.real_country_code) {
        n.probe_failed = true
      }
    })

    if (updated > 0) {
      const extra = mismatchNum > 0 ? `，发现 ${mismatchNum} 个名实不符节点` : ''
      ElMessage.success(`实测完成：已确认 ${updated}/${targets.length} 个节点的真实落地国家${extra}`)
    } else {
      ElMessage.info(`探测完成，目标节点暂未返回落地国家信息（可能屏蔽了探测地址或节点超时）`)
    }
  } catch (err) {
    ElMessage.error('实测落地国家失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    probingRealCountries.value = false
  }
}

const handleFixMismatchNodes = () => {
  const targets = basePoolNodes.value.filter(n => getNodeLocation(n, ipLocationMap.value).mismatch)
  if (targets.length === 0) {
    ElMessage.info('当前没有需要修正的名实不符节点')
    return
  }

  let fixedCount = 0
  targets.forEach(n => {
    const loc = getNodeLocation(n, ipLocationMap.value)
    if (!loc.mismatch) return
    const corrected = correctNodeNameToRealCountry(n.name, loc)
    if (corrected && corrected !== n.name) {
      n.name = corrected
      if (n.raw) {
        n.raw.name = corrected
      }
      fixedCount++
    }
  })

  if (fixedCount > 0) {
    activeCountryFilter.value = 'ALL'
    ElMessage.success(`已修正并归类 ${fixedCount} 个节点（名称已同步为实测落地国家并追加 -T）`)
  }
}

const isNodeSelected = (id) => selectedNodeIds.value.includes(id)

const toggleNodeSelection = (id) => {
  const idx = selectedNodeIds.value.indexOf(id)
  if (idx > -1) {
    selectedNodeIds.value.splice(idx, 1)
  } else {
    selectedNodeIds.value.push(id)
  }
}

const selectAll = () => {
  selectedNodeIds.value = filteredNodes.value.map(n => n.id)
}

const selectNone = () => {
  selectedNodeIds.value = []
}

const selectOnlyNew = () => {
  selectedNodeIds.value = filteredNodes.value
    .filter(n => !n.is_existing)
    .map(n => n.id)
}

const getDelayClass = (delay) => {
  if (delay === -2) return 'delay-none'
  if (!delay || delay <= 0) return 'delay-dead'
  if (delay < 300) return 'delay-fast'
  if (delay < 800) return 'delay-medium'
  return 'delay-slow'
}

const handleTestSingleFetchedNodeDelay = async (node) => {
  if (!node || node.testing_delay) return
  node.testing_delay = true
  try {
    const payload = { ...(node.raw || node), name: node.name }
    const res = await api.testNodesDelay({
      nodes: [payload],
      test_url: activeTestUrl.value,
      profile_name: currentProfile.value
    })
    const delays = res.data.delays || {}
    const newDelay = delays[node.name] !== undefined ? delays[node.name] : -1
    node.delay = newDelay
    if (node.raw) {
      node.raw.delay = newDelay
    }
    if (newDelay > 0) {
      node.is_filtered = false
      node.filter_reason = ''
      ElMessage.success(`「${node.name}」延迟: ${newDelay} ms`)
    } else {
      node.is_filtered = true
      node.filter_reason = '超时'
      ElMessage.warning(`「${node.name}」连接超时`)
    }
  } catch (err) {
    ElMessage.error('重新测速失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    node.testing_delay = false
  }
}

const openImportDrawer = () => {
  if (selectedNodeIds.value.length === 0) {
    ElMessage.warning('请先点击卡片勾选要导入的节点')
    return
  }
  loadSavedGroupSelection()
  importDrawerVisible.value = true
}

const selectAllGroups = () => {
  selectedGroupNames.value = currentGroups.value.map(g => g.name)
  saveCurrentGroupSelection()
}

const clearAllGroups = () => {
  selectedGroupNames.value = []
  saveCurrentGroupSelection()
}

const confirmImport = async () => {
  const boundSourceName = getActiveExtractSource()

  const nodesToImport = fetchedNodes.value.filter(n => selectedNodeIds.value.includes(n.id)).map(n => {
    const raw = { ...(n.raw || n) }
    // 如果使用常用源提取节点，则记录提取到的节点绑定到常用源的名称
    const sName = boundSourceName || n.sub_source || raw.sub_source
    if (sName && sName !== '自建节点' && sName !== '外部订阅') {
      raw.sub_source = sName
    } else if (sName) {
      raw.sub_source = sName
    } else {
      raw.sub_source = '外部订阅'
    }

    // 排除节点末尾附带的订阅用户信息（流量、到期、3x-ui用户哈希等）并补全国旗代码
    const cleanName = stripSubscriptionUserInfo(raw.name || n.name || '')
    const formattedName = formatNodeNameWithFlag(cleanName, raw, ipLocationMap.value)
    raw.name = formattedName
    n.name = formattedName
    if (n.raw) {
      n.raw.name = formattedName
    }

    return raw
  })
  if (nodesToImport.length === 0) {
    ElMessage.warning('未选择任何有效节点')
    return
  }

  importing.value = true
  try {
    const res = await api.importNodes({
      profile_name: currentProfile.value,
      nodes: nodesToImport,
      target_groups: selectedGroupNames.value,
      overwrite: overwriteOption.value
    })

    ElMessage.success({
      message: `导入成功！新增 ${res.data.added_count} 个，覆盖更新 ${res.data.updated_count} 个`,
      duration: 5000
    })

    importDrawerVisible.value = false

    // 将已导入节点标记为已存在状态，并清空当前已导入的选中卡片
    const importedIds = new Set(selectedNodeIds.value)
    fetchedNodes.value.forEach(n => {
      if (importedIds.has(n.id)) {
        n.is_existing = true
      }
    })
    selectedNodeIds.value = []

    await loadProfiles()
    await loadProfileDetail(currentProfile.value)
  } catch (err) {
    ElMessage.error('导入失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    importing.value = false
  }
}

const openProfileModal = () => {
  profileModalVisible.value = true
}

const switchProfile = async (name) => {
  currentProfile.value = name
  await loadProfileDetail(name)
  profileModalVisible.value = false
  ElMessage.success(`已切换母本: ${name}`)
}

const handleDownloadProfile = async () => {
  if (!newProfileUrl.value.trim()) {
    ElMessage.warning('请输入订阅链接')
    return
  }
  downloadingProfile.value = true
  try {
    const res = await api.downloadProfile({
      url: newProfileUrl.value.trim()
    })
    ElMessage.success(res.data.message || '下载并自动识别保存成功！')
    newProfileUrl.value = ''
    await loadProfiles()
    if (res.data.filename) {
      currentProfile.value = res.data.filename
      await loadProfileDetail(res.data.filename)
    }
    profileActiveTab.value = 'list'
  } catch (err) {
    ElMessage.error('下载失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    downloadingProfile.value = false
  }
}

const handleFileChange = (uploadFile) => {
  uploadedFile.value = uploadFile.raw
}

const handleUploadProfile = async () => {
  if (!uploadedFile.value) return
  uploadingProfile.value = true
  try {
    const fd = new FormData()
    fd.append('file', uploadedFile.value)
    const res = await api.uploadProfile(fd)
    ElMessage.success(res.data.message)
    uploadedFile.value = null
    await loadProfiles()
    profileActiveTab.value = 'list'
  } catch (err) {
    ElMessage.error('上传失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    uploadingProfile.value = false
  }
}

const handleCreateDefaultTemplate = async () => {
  try {
    const res = await api.createDefaultProfile(templateProfileName.value)
    ElMessage.success(res.data.message)
    await loadProfiles()
    profileActiveTab.value = 'list'
  } catch (err) {
    ElMessage.error('创建失败: ' + (err.response?.data?.detail || err.message))
  }
}

const handleDeleteProfile = async (name) => {
  try {
    await api.deleteProfile(name)
    ElMessage.success('已删除母本')
    if (currentProfile.value === name) {
      currentProfile.value = ''
    }
    await loadProfiles()
  } catch (err) {
    ElMessage.error('删除失败: ' + (err.response?.data?.detail || err.message))
  }
}

const openProfileEditor = async (name) => {
  editorProfileName.value = name
  editorActiveTab.value = 'groups'
  profileEditorVisible.value = true
  loadingEditorData.value = true
  try {
    const res = await api.getProfileStructure(name)
    editorProxies.value = res.data.proxies || []
    resolveMissingLocations(editorProxies.value)
    editorGroups.value = res.data.proxy_groups || []
    editorRules.value = res.data.rules || []
    editorRulesCount.value = res.data.rules_count || 0
    rawYamlContent.value = res.data.raw_yaml || ''
    selectedEditGroup.value = editorGroups.value[0] || null
    groupSearchQuery.value = ''
    proxySearchQuery.value = ''
    nodesToAddToCurrentGroup.value = []
    selectedEditorNodeNames.value = []
    activeProxySourceTab.value = 'ALL'
  } catch (err) {
    ElMessage.error('读取母本配置失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    loadingEditorData.value = false
  }
}

const handleOpenCurrentProfileGroups = () => {
  if (!currentProfile.value) {
    ElMessage.warning('当前未载入任何母本配置')
    return
  }
  openProfileEditor(currentProfile.value)
}

const openYamlEditor = (name) => {
  openProfileEditor(name)
  editorActiveTab.value = 'yaml'
}

const selectGroupForEdit = (grp) => {
  selectedEditGroup.value = grp
  nodesToAddToCurrentGroup.value = []
}

const openAddGroupDialog = () => {
  newGroupForm.value = {
    name: '',
    type: 'select',
    url: 'http://cp.cloudflare.com/generate_204',
    interval: 300,
    tolerance: 50
  }
  newGroupRules.value = []
  newGroupRuleType.value = 'DOMAIN-SUFFIX'
  newGroupRulePayload.value = ''
  addGroupDialogVisible.value = true
}

const addNewGroupRule = () => {
  const payload = newGroupRulePayload.value.trim()
  if (!payload) {
    ElMessage.warning('请输入域名规则内容 (例如: google.com 或 openai)')
    return
  }
  const type = newGroupRuleType.value

  // 1. 检查是否在当前新建列表中已存在
  if (newGroupRules.value.some(r => r.type.toUpperCase() === type.toUpperCase() && r.payload.toLowerCase() === payload.toLowerCase())) {
    ElMessage.warning('当前新建列表中已存在此规则')
    return
  }

  // 2. 检查是否在现有母本策略组中存在
  const conflictRules = []
  editorRules.value.forEach((r, idx) => {
    if (typeof r !== 'string') return
    const parts = r.split(',').map(s => s.trim())
    if (parts.length >= 3 &&
        parts[0].toUpperCase() === type.toUpperCase() &&
        parts[1].toLowerCase() === payload.toLowerCase()) {
      conflictRules.push({ index: idx, group: parts[2], raw: r })
    }
  })

  const doInsertNewRule = () => {
    newGroupRules.value.push({ type, payload })
    newGroupRulePayload.value = ''
    ElMessage.success(`已添加规则: ${type},${payload}`)
  }

  if (conflictRules.length > 0) {
    const otherGroups = [...new Set(conflictRules.map(c => c.group))].join('、')
    ElMessageBox.confirm(
      `规则「${type},${payload}」已存在于策略组「${otherGroups}」中，是否从原策略组删除并关联至此新建策略组？`,
      '规则冲突提示',
      {
        confirmButtonText: '删除原规则并关联',
        cancelButtonText: '取消',
        type: 'warning'
      }
    ).then(() => {
      // 从母本现有规则中删除该旧规则
      editorRules.value = editorRules.value.filter(r => {
        if (typeof r !== 'string') return true
        const p = r.split(',').map(s => s.trim())
        return !(p.length >= 3 &&
                 p[0].toUpperCase() === type.toUpperCase() &&
                 p[1].toLowerCase() === payload.toLowerCase())
      })
      doInsertNewRule()
    }).catch(() => {
      ElMessage.info('已取消操作')
    })
  } else {
    doInsertNewRule()
  }
}

const removeNewGroupRule = (idx) => {
  newGroupRules.value.splice(idx, 1)
}

const confirmAddNewGroup = () => {
  const gName = newGroupForm.value.name.trim()
  if (!gName) {
    ElMessage.warning('请输入策略组名称')
    return
  }
  if (editorGroups.value.some(g => g.name === gName)) {
    ElMessage.warning('策略组名称已存在')
    return
  }
  const newG = {
    name: gName,
    type: newGroupForm.value.type || 'select',
    proxies: []
  }
  if (newG.type !== 'select') {
    newG.url = newGroupForm.value.url || 'http://cp.cloudflare.com/generate_204'
    newG.interval = newGroupForm.value.interval || 300
    newG.tolerance = newGroupForm.value.tolerance || 50
  }
  editorGroups.value.push(newG)
  selectedEditGroup.value = newG

  // 写入新建时配置的域名规则
  if (newGroupRules.value && newGroupRules.value.length > 0) {
    newGroupRules.value.forEach(r => {
      const ruleStr = `${r.type},${r.payload.trim()},${gName}`
      const matchIdx = editorRules.value.findIndex(item => {
        const p = String(item).split(',')[0].trim().toUpperCase()
        return p === 'MATCH' || p === 'GEOIP'
      })
      if (matchIdx !== -1) {
        editorRules.value.splice(matchIdx, 0, ruleStr)
      } else {
        editorRules.value.push(ruleStr)
      }
    })
  }

  addGroupDialogVisible.value = false
  ElMessage.success(`成功创建策略组: ${gName}`)
}

const handleDeleteGroup = (groupName) => {
  editorGroups.value = editorGroups.value.filter(g => g.name !== groupName)
  if (selectedEditGroup.value && selectedEditGroup.value.name === groupName) {
    selectedEditGroup.value = editorGroups.value[0] || null
  }
  // 同步移除专属该策略组的规则
  if (editorRules.value && editorRules.value.length > 0) {
    editorRules.value = editorRules.value.filter(r => {
      if (typeof r !== 'string') return true
      const parts = r.split(',').map(s => s.trim())
      return !(parts.length >= 3 && parts[2] === groupName)
    })
  }
  ElMessage.success(`已删除策略组: ${groupName}`)
}

const handleQuickAddProxiesToGroup = (selectedNames) => {
  if (!selectedEditGroup.value) return
  if (!selectedEditGroup.value.proxies) selectedEditGroup.value.proxies = []
  const currSet = new Set(selectedEditGroup.value.proxies)
  for (const name of selectedNames) {
    if (!currSet.has(name)) {
      selectedEditGroup.value.proxies.push(name)
      currSet.add(name)
    }
  }
  nodesToAddToCurrentGroup.value = []
}

const addAllProxiesToCurrentGroup = () => {
  if (!selectedEditGroup.value) return
  if (!selectedEditGroup.value.proxies) selectedEditGroup.value.proxies = []
  const currSet = new Set(selectedEditGroup.value.proxies)
  let count = 0
  for (const p of editorProxies.value) {
    if (!currSet.has(p.name)) {
      selectedEditGroup.value.proxies.push(p.name)
      currSet.add(p.name)
      count++
    }
  }
  ElMessage.success(`已加入 ${count} 个节点`)
}

const clearCurrentGroupProxies = () => {
  if (!selectedEditGroup.value) return
  selectedEditGroup.value.proxies = []
}

const removeProxyFromCurrentGroup = (pIdx) => {
  if (!selectedEditGroup.value || !selectedEditGroup.value.proxies) return
  selectedEditGroup.value.proxies.splice(pIdx, 1)
}

const moveProxyOrder = (pIdx, direction) => {
  if (!selectedEditGroup.value || !selectedEditGroup.value.proxies) return
  const list = selectedEditGroup.value.proxies
  const targetIdx = pIdx + direction
  if (targetIdx < 0 || targetIdx >= list.length) return
  const temp = list[pIdx]
  list[pIdx] = list[targetIdx]
  list[targetIdx] = temp
}

const getNodeGroupsCount = (proxyName) => {
  return editorGroups.value.filter(g => (g.proxies || []).includes(proxyName)).length
}

const getNodeGroupsTooltip = (proxyName) => {
  const groups = editorGroups.value.filter(g => (g.proxies || []).includes(proxyName)).map(g => g.name)
  return groups.length > 0 ? groups.join(', ') : '未被任何策略组包含'
}

const openAddNodeModal = () => {
  isEditingExistingNode.value = false
  nodeAddMode.value = 'link'
  nodeLinkInput.value = ''
  const defaultSubSource = activeProxySourceTab.value === 'ALL' ? '自建节点' : activeProxySourceTab.value
  currentNodeForm.value = {
    name: '',
    type: 'hysteria2',
    server: '',
    port: 443,
    password: '',
    sni: '',
    'skip-cert-verify': true,
    'hop-interval': '',
    sub_source: defaultSubSource
  }
  // 默认勾选所有策略组
  newNodeTargetGroupNames.value = editorGroups.value.map(g => g.name)
  editNodeModalVisible.value = true
}

const openEditNodeDetail = (node) => {
  isEditingExistingNode.value = true
  nodeAddMode.value = 'form'
  oldEditingNodeName = node.name || ''
  const copy = JSON.parse(JSON.stringify(node))

  // 1. 若配置了跳跃端口 ports (如 27000-30000)，输入框优先回显跳跃范围，避免被首个 port 覆盖
  if (copy.ports) {
    copy.port = String(copy.ports)
  }

  // 2. 读取 hop-interval 参数，若无此参数则输入框留空
  const rawHop = copy['hop-interval'] ?? copy['hop_interval']
  if (rawHop !== undefined && rawHop !== null && String(rawHop).trim() !== '') {
    copy['hop-interval'] = rawHop
  } else {
    copy['hop-interval'] = ''
  }

  copy.sub_source = copy.sub_source || getNodeSubSource(node)
  currentNodeForm.value = copy
  newNodeTargetGroupNames.value = editorGroups.value
    .filter(g => (g.proxies || []).includes(node.name))
    .map(g => g.name)
  editNodeModalVisible.value = true
}

const confirmSaveNode = async () => {
  if (!isEditingExistingNode.value && nodeAddMode.value === 'link') {
    const rawLink = nodeLinkInput.value.trim()
    if (!rawLink) {
      ElMessage.warning('请输入节点分享链接')
      return
    }
    try {
      const res = await api.parseNodeLink(rawLink)
      const parsedNode = res.data.node
      parsedNode.name = formatNodeNameWithFlag(parsedNode.name, parsedNode, ipLocationMap.value)
      if (editorProxies.value.some(p => p.name === parsedNode.name)) {
        parsedNode.name = `${parsedNode.name}_${Date.now().toString().slice(-4)}`
      }
      if (!parsedNode.sub_source) {
        parsedNode.sub_source = activeProxySourceTab.value === 'ALL' ? '自建节点' : activeProxySourceTab.value
      }
      editorProxies.value.unshift(parsedNode)
      // 添加到选中的策略组
      if (newNodeTargetGroupNames.value.length > 0) {
        editorGroups.value.forEach(g => {
          if (newNodeTargetGroupNames.value.includes(g.name)) {
            if (!g.proxies) g.proxies = []
            if (!g.proxies.includes(parsedNode.name)) {
              g.proxies.push(parsedNode.name)
            }
          }
        })
      }
      editNodeModalVisible.value = false
      ElMessage.success(`成功解析并添加节点: ${parsedNode.name}，并加入 ${newNodeTargetGroupNames.value.length} 个策略组`)
    } catch (err) {
      ElMessage.error(err.response?.data?.detail || err.message || '解析节点链接失败')
    }
    return
  }

  // 手动表单保存
  const f = currentNodeForm.value
  if (!f.name || !f.name.trim()) {
    ElMessage.warning('请输入节点名称')
    return
  }
  if (!f.server || !f.server.trim()) {
    ElMessage.warning('请输入服务器地址')
    return
  }

  const cleanNode = { ...f, name: f.name.trim(), server: f.server.trim() }
  if (!isEditingExistingNode.value) {
    cleanNode.name = formatNodeNameWithFlag(cleanNode.name, cleanNode, ipLocationMap.value)
  }
  if (cleanNode.sub_source && String(cleanNode.sub_source).trim()) {
    cleanNode.sub_source = String(cleanNode.sub_source).trim()
  } else {
    cleanNode.sub_source = activeProxySourceTab.value === 'ALL' ? '自建节点' : activeProxySourceTab.value
  }
  const portStr = String(f.port || '').trim()
  if (portStr.includes('-') || portStr.includes(',')) {
    cleanNode.ports = portStr
    const firstP = parseInt(portStr.split(/[-,\s]/)[0])
    cleanNode.port = isNaN(firstP) ? 443 : firstP
  } else {
    cleanNode.port = parseInt(portStr) || 443
    delete cleanNode.ports
  }

  // 端口跳跃间隔 (hop-interval) 处理：
  // 填写数值后（单位为秒），添加上 hop-interval 参数；删除数值后删除 hop-interval 参数
  const hopVal = f['hop-interval']
  if (hopVal !== undefined && hopVal !== null && String(hopVal).trim() !== '') {
    const hopInt = parseInt(String(hopVal).trim(), 10)
    if (!isNaN(hopInt) && hopInt > 0) {
      cleanNode['hop-interval'] = hopInt
    } else {
      delete cleanNode['hop-interval']
    }
  } else {
    delete cleanNode['hop-interval']
  }
  delete cleanNode['hop_interval']

  if (isEditingExistingNode.value) {
    const idx = editorProxies.value.findIndex(p => p.name === oldEditingNodeName)
    if (idx !== -1) {
      editorProxies.value[idx] = cleanNode
    }
    // 如果重命名了节点，同步更新策略组引用
    // 同步更新策略组引用与增减所属策略组
    editorGroups.value.forEach(g => {
      if (!g.proxies) g.proxies = []
      if (oldEditingNodeName !== cleanNode.name) {
        g.proxies = g.proxies.map(p => (p === oldEditingNodeName ? cleanNode.name : p))
      }
      const shouldHave = newNodeTargetGroupNames.value.includes(g.name)
      const has = g.proxies.includes(cleanNode.name)
      if (shouldHave && !has) {
        g.proxies.push(cleanNode.name)
      } else if (!shouldHave && has) {
        g.proxies = g.proxies.filter(p => p !== cleanNode.name)
      }
    })
    ElMessage.success('节点参数及所属策略组已更新')
  } else {
    if (editorProxies.value.some(p => p.name === cleanNode.name)) {
      ElMessage.warning('节点名称已存在，请使用不同名称')
      return
    }
    editorProxies.value.unshift(cleanNode)
    if (newNodeTargetGroupNames.value.length > 0) {
      editorGroups.value.forEach(g => {
        if (newNodeTargetGroupNames.value.includes(g.name)) {
          if (!g.proxies) g.proxies = []
          if (!g.proxies.includes(cleanNode.name)) {
            g.proxies.push(cleanNode.name)
          }
        }
      })
    }
    ElMessage.success(`成功添加节点: ${cleanNode.name}，并加入 ${newNodeTargetGroupNames.value.length} 个策略组`)
  }
  editNodeModalVisible.value = false
}

const handleDeleteProxy = (nodeName) => {
  editorProxies.value = editorProxies.value.filter(p => p.name !== nodeName)
  selectedEditorNodeNames.value = selectedEditorNodeNames.value.filter(n => n !== nodeName)
  // 同步从所有策略组中移除
  editorGroups.value.forEach(g => {
    if (g.proxies) {
      g.proxies = g.proxies.filter(p => p !== nodeName)
    }
  })
  ElMessage.success(`已删除节点: ${nodeName}`)
}

const handleClearAllProxies = () => {
  editorProxies.value = []
  selectedEditorNodeNames.value = []
  editorGroups.value.forEach(g => {
    if (g.proxies) {
      g.proxies = g.proxies.filter(p => ['DIRECT', 'REJECT'].includes(p) || editorGroups.value.some(grp => grp.name === p))
    }
  })
  ElMessage.success('已清空母本中所有节点')
}

const handleTestAllProfileNodesDelay = async () => {
  const targetNodes = currentTabProxies.value
  if (!targetNodes || targetNodes.length === 0) {
    ElMessage.info('当前页签下暂无可测试的节点')
    return
  }
  testingProfileDelays.value = true
  const tabLabel = activeProxySourceTab.value === 'ALL' ? '全部' : activeProxySourceTab.value
  ElMessage.info(`正在通过 Mihomo 内核测定【${tabLabel}】的 ${targetNodes.length} 个节点的 Unified Delay 真实 RTT 延迟...`)
  try {
    const res = await api.testNodesDelay({
      nodes: targetNodes,
      test_url: activeTestUrl.value,
      profile_name: editorProfileName.value || currentProfile.value
    })
    const delays = res.data.delays || {}
    targetNodes.forEach(p => {
      if (delays[p.name] !== undefined) {
        p.delay = delays[p.name]
      }
    })
    ElMessage.success(`测延迟完成（已更新【${tabLabel}】共 ${res.data.total || targetNodes.length} 个节点的延迟）`)
  } catch (err) {
    ElMessage.error('测试延迟失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    testingProfileDelays.value = false
  }
}

const handleTestSingleProfileNodeDelay = async (node) => {
  if (!node) return
  node.delay = 0
  try {
    const res = await api.testNodesDelay({
      nodes: [node],
      test_url: activeTestUrl.value,
      profile_name: editorProfileName.value || currentProfile.value
    })
    const delays = res.data.delays || {}
    if (delays[node.name] !== undefined) {
      node.delay = delays[node.name]
      if (node.delay > 0) {
        ElMessage.success(`「${node.name}」延迟: ${node.delay} ms`)
      } else {
        ElMessage.warning(`「${node.name}」连接超时`)
      }
    }
  } catch (err) {
    ElMessage.error('测试延迟失败')
    node.delay = -1
  }
}

const switchEditorTab = async (tab) => {
  if (tab === editorActiveTab.value) return

  // 1. 如果切向 YAML 源码：先从当前可视化数据生成最新 YAML 预览
  if (tab === 'yaml') {
    loadingEditorData.value = true
    try {
      const res = await api.previewProfileYaml(editorProfileName.value, {
        proxies: editorProxies.value,
        proxy_groups: editorGroups.value,
        rules: editorRules.value
      })
      rawYamlContent.value = res.data.yaml
      editorActiveTab.value = 'yaml'
    } catch (err) {
      ElMessage.error('生成 YAML 预览失败: ' + (err.response?.data?.detail || err.message))
    } finally {
      loadingEditorData.value = false
    }
    return
  }

  // 2. 如果从 YAML 源码切回 可视化面板：解析源码中的节点和策略组
  if (editorActiveTab.value === 'yaml') {
    loadingEditorData.value = true
    try {
      const res = await api.parseYamlText(rawYamlContent.value)
      editorProxies.value = res.data.proxies || []
    resolveMissingLocations(editorProxies.value)
      editorGroups.value = res.data.proxy_groups || []
      if (res.data.rules) editorRules.value = res.data.rules
      if (!selectedEditGroup.value || !editorGroups.value.some(g => g.name === selectedEditGroup.value.name)) {
        selectedEditGroup.value = editorGroups.value[0] || null
      }
      editorActiveTab.value = tab
    } catch (err) {
      ElMessage.error('YAML 语法存在错误，无法解析为可视化结构: ' + (err.response?.data?.detail || err.message))
      return
    } finally {
      loadingEditorData.value = false
    }
    return
  }

  editorActiveTab.value = tab
}

const handleSaveEditorData = async () => {
  savingEditor.value = true
  try {
    if (editorActiveTab.value === 'yaml') {
      await api.saveRawYaml(editorProfileName.value, rawYamlContent.value)
    } else {
      const cleanProxies = editorProxies.value.map(p => {
        const copy = { ...p }
        delete copy.real_country_code
        delete copy.real_ip
        delete copy.probe_failed
        return copy
      })
      await api.saveProfileStructure(editorProfileName.value, {
        proxies: cleanProxies,
        proxy_groups: editorGroups.value,
        rules: editorRules.value
      })
    }
    ElMessage.success('母本配置保存成功，已自动生成快照备份！')
    profileEditorVisible.value = false
    await loadProfiles()
    await loadProfileDetail(editorProfileName.value)
  } catch (err) {
    ElMessage.error('保存失败: ' + (err.response?.data?.detail || err.message))
  } finally {
    savingEditor.value = false
  }
}

const openBackups = async (name) => {
  backupProfileName.value = name
  try {
    const res = await api.getBackups(name)
    backupsList.value = res.data
    backupDrawerVisible.value = true
  } catch (err) {
    ElMessage.error('获取备份列表失败')
  }
}

const handleRestoreBackup = async (filename) => {
  try {
    await api.restoreBackup(backupProfileName.value, filename)
    ElMessage.success('恢复快照成功')
    backupDrawerVisible.value = false
    await loadProfiles()
    await loadProfileDetail(backupProfileName.value)
  } catch (err) {
    ElMessage.error('恢复失败: ' + (err.response?.data?.detail || err.message))
  }
}

const editingSourceId = ref(null)

const openSourceModal = () => {
  sourceModalVisible.value = true
}

const openAddSourceDialog = () => {
  editingSourceId.value = null
  sourceForm.value = { name: '', url: '', notes: '' }
  addSourceDialogVisible.value = true
}

const openEditSourceDialog = (row) => {
  editingSourceId.value = row.id
  sourceForm.value = {
    name: row.name || '',
    url: row.url || '',
    notes: row.notes || ''
  }
  addSourceDialogVisible.value = true
}

const handleSaveSource = async () => {
  if (!sourceForm.value.name || !sourceForm.value.url) {
    ElMessage.warning('请填写名称与链接')
    return
  }
  try {
    if (editingSourceId.value) {
      await api.updateSource(editingSourceId.value, sourceForm.value)
      ElMessage.success('订阅源已更新')
    } else {
      await api.addSource(sourceForm.value)
      ElMessage.success('添加成功')
    }
    addSourceDialogVisible.value = false
    await loadSources()
  } catch (err) {
    ElMessage.error(editingSourceId.value ? '更新失败' : '保存失败')
  }
}

const handleDeleteSource = async (id) => {
  try {
    await api.deleteSource(id)
    ElMessage.success('已删除订阅源')
    await loadSources()
  } catch (err) {
    ElMessage.error('删除失败')
  }
}
</script>

<style scoped>
/* ================= 3X-UI 纯净科技暗黑风格 ================= */
.xui-app-container {
  min-height: 100vh;
  background-color: #1a1b1f; /* 3X-UI 深邃纯正暗黑蓝 */
  color: #c9d1d9;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  display: flex;
  flex-direction: column;
}

/* 顶部导航条 (已删除 3X 标，高度由 54px 调宽至 60px，间距舒展) */
.xui-top-header {
  height: 60px;
  background-color: #23252b;
  border-bottom: 1px solid #2a2d36;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 32px;
  position: sticky;
  top: 0;
  z-index: 50;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.3);
}

.header-brand-section {
  display: flex;
  align-items: center;
  gap: 20px;
  order: 1;
}

.status-pill-3x {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: #2a2d36;
  border: 1px solid #323642;
  border-radius: 20px;
  padding: 4px 14px;
  font-size: 13px;
}

.status-live-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background-color: #3fb950;
  box-shadow: 0 0 8px #3fb950;
}

.status-tip-text {
  color: #8b949e;
}

.status-name-text {
  color: #f0f6fc;
  font-weight: 600;
}

.profile-select-inline {
  display: flex;
  align-items: center;
  gap: 10px;
}

.inline-label {
  font-size: 13px;
  color: #8b949e;
}

.select-row-flex {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.select-sub-info {
  font-size: 11px;
  color: #8b949e;
}

.header-action-section {
  display: flex;
  align-items: center;
  gap: 12px;
  order: 3;
}

.header-nav-btns-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

/* 按钮规范 (3X-UI 经典暗色/深蓝科技) */
.xui-nav-btn {
  background: #2a2d36;
  border: 1px solid #323642;
  color: #cbd5e1;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 500;
  padding: 6px 14px;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  cursor: pointer;
  transition: all 0.18s ease;
}

.xui-nav-btn:hover {
  background: #2f333e;
  border-color: #3b82f6;
  color: #ffffff;
}

.xui-std-btn {
  background: #2a2d36;
  border: 1px solid #323642;
  color: #cbd5e1;
  border-radius: 6px;
  font-size: 13px;
  padding: 7px 16px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  transition: all 0.18s ease;
}

.xui-std-btn:hover {
  background: #2f333e;
  color: #ffffff;
}

.xui-primary-btn {
  background: linear-gradient(135deg, #1f6feb, #1a56db);
  border: 1px solid #388bfd;
  color: #ffffff;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  padding: 7px 18px;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  cursor: pointer;
  transition: all 0.18s ease;
}

.xui-primary-btn:hover:not(:disabled) {
  background: #2563eb;
  box-shadow: 0 0 12px rgba(37, 99, 235, 0.45);
}

.xui-primary-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 主工作区内容 (加大垂直留白，呼吸感强) */
.xui-main-content {
  flex: 1;
  padding: 28px 36px;
  max-width: 1600px;
  width: 100%;
  margin: 0 auto;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 22px; /* 板块间距拉大，不再局促 */
}

/* 顶部指标卡片 */
/* 工作区左右布局容器：始终保持伸展对齐，确保右侧最小高度与左侧严格平齐 */
.xui-workspace-split {
  display: flex;
  align-items: stretch;
  gap: 20px;
  width: 100%;
}

/* 左侧指标卡片侧栏 */
.xui-metrics-sidebar {
  width: 280px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
  position: sticky;
  top: 20px;
  align-self: flex-start; /* 正常有大量卡片时自然吸顶浮动 */
}

.xui-metrics-sidebar.is-empty-nodes {
  position: static;
  align-self: stretch;
  height: auto;
}

/* 未添加节点卡片时，左侧 4 张卡片平分整体高度，整体高度严格等于右侧 */
.xui-metrics-sidebar.is-empty-nodes .xui-metric-box {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}

/* 右侧节点池主工作区 */
.xui-pool-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-self: stretch;
}

/* 无论是否添加节点、节点数量多少，右侧卡片面板最小高度均与左边 4 张卡片平齐 (~430px) */
.xui-pool-main .xui-card-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 430px;
  box-sizing: border-box;
}

.xui-pool-main .xui-card-panel .panel-inner-body {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.xui-pool-main.is-empty-nodes .xui-card-panel .panel-inner-body {
  justify-content: center;
}

.xui-metric-box.clickable-metric {
  cursor: pointer;
  transition: border-color 0.2s ease, background-color 0.2s ease, transform 0.15s ease;
}

.xui-metric-box.clickable-metric:hover {
  border-color: #58a6ff;
  background-color: #262932;
  transform: translateY(-1px);
}

@media (max-width: 1080px) {
  .xui-workspace-split {
    flex-direction: column;
  }
  .xui-metrics-sidebar {
    width: 100%;
    position: static;
    display: grid;
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 640px) {
  .xui-metrics-sidebar {
    grid-template-columns: 1fr;
  }
}

.xui-metric-box {
  background-color: #23252b;
  border: 1px solid #2a2d36;
  border-radius: 10px;
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 88px;
  transition: border-color 0.2s ease;
}

.xui-metric-box:hover {
  border-color: #3a3f4d;
}

.metric-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.m-title {
  font-size: 13px;
  color: #8b949e;
  font-weight: 500;
}

.m-val {
  font-size: 24px;
  font-weight: 700;
  color: #f0f6fc;
  margin: 4px 0;
}

.m-unit {
  font-size: 13px;
  font-weight: normal;
  color: #8b949e;
}

.m-val.text-green {
  color: #3fb950;
}

.m-val.text-blue {
  color: #58a6ff;
}

.m-sub {
  font-size: 12px;
  color: #8b949e;
}

/* 3X-UI 风格卡片面板 */
.xui-card-panel {
  background-color: #23252b;
  border: 1px solid #2a2d36;
  border-radius: 10px;
  overflow: hidden;
}

.test-url-option {
  display: flex;
  flex-direction: column;
  padding: 3px 0;
  line-height: 1.3;
}
.test-url-option .opt-name {
  font-size: 13px;
  font-weight: 500;
  color: #f0f6fc;
}
.test-url-option .opt-desc {
  font-size: 11px;
  color: #8b949e;
}
.panel-head-bar {
  padding: 14px 22px;
  border-bottom: 1px solid #2a2d36;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #282b33;
}

.panel-head-title {
  font-size: 14px;
  font-weight: 600;
  color: #f0f6fc;
}

.panel-head-title-flex {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
  font-weight: 600;
  color: #f0f6fc;
}

.panel-num-pill {
  background: #2d313c;
  color: #58a6ff;
  border: 1px solid #353a47;
  font-size: 11px;
  font-weight: 700;
  padding: 1px 8px;
  border-radius: 10px;
}

.panel-head-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.quick-src-label {
  font-size: 13px;
  color: #8b949e;
  margin-right: 6px;
}

.panel-head-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.test-url-selector-wrap,
.quick-source-wrap {
  display: flex;
  align-items: center;
}

.header-test-select {
  width: 220px;
}

.header-source-select {
  width: 170px;
}

.panel-inner-body {
  padding: 20px 22px;
}

.fetch-action-bar {
  display: flex;
  gap: 12px;
}

.fetch-input-group {
  flex: 1;
  display: flex;
  gap: 12px;
}

.fetch-input-field {
  flex: 1;
}

.fetch-paste-btn {
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
  color: #8b949e !important;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 38px;
  padding: 0;
  border-radius: 6px;
  transition: all 0.2s ease;
  outline: none !important;
}

.fetch-paste-btn:hover {
  color: #58a6ff !important;
  background: rgba(88, 166, 255, 0.1) !important;
}

.fetch-paste-btn .el-icon {
  font-size: 19px !important;
  margin: 0 !important;
}

.panel-note-line {
  margin-top: 12px;
  font-size: 12px;
  color: #8b949e;
  display: flex;
  align-items: center;
  gap: 6px;
}

.note-dot {
  width: 5px;
  height: 5px;
  background: #58a6ff;
  border-radius: 50%;
}

.xui-mini-btn-group {
  display: flex;
  background: #1a1b1f;
  border: 1px solid #2e323b;
  border-radius: 6px;
  padding: 2px;
}

.m-btn {
  background: transparent;
  border: none;
  color: #8b949e;
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.m-btn:hover {
  color: #f0f6fc;
  background: #2e323b;
}

.m-btn.m-btn-highlight {
  color: #3fb950;
}

/* ================= 3X-UI 节点网格卡片 (高级沉稳配色) ================= */
.xui-nodes-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(245px, 1fr));
  gap: 12px;
}

.xui-node-card {
  background-color: #1e2026; /* 沉静石墨炭灰 */
  border: 1px solid #2d3039;
  border-radius: 8px;
  padding: 11px 13px;
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease;
  user-select: none;
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 62px;
}

.xui-node-card:hover {
  border-color: #3f4450;
  background-color: #242730;
}

/* 选中态：完全不需要外部描边，石墨灰微提亮，仅靠右上角蓝圈勾选识别 */
.xui-node-card.card-selected {
  background-color: #1e2026;
  border-color: #2d3039;
  box-shadow: none !important;
}

.xui-node-card.card-selected:hover {
  border-color: #3f4450;
  background-color: #242730;
}

.xui-metric-box.metric-active-tab {
  border-color: #94a3b8 !important;
  box-shadow: 0 0 0 1px #94a3b8, 0 4px 14px rgba(148, 163, 184, 0.18) !important;
  background-color: #262932 !important;
}

.xui-metric-box.metric-active-tab:hover {
  border-color: #cbd5e1 !important;
  box-shadow: 0 0 0 1px #cbd5e1, 0 4px 16px rgba(203, 213, 225, 0.22) !important;
}

.m-btn.m-btn-active {
  color: #ffffff;
  background: #2e323d;
  font-weight: 600;
}


.node-title-wrapper {
  display: flex;
  align-items: center;
  gap: 7px;
  flex: 1;
  min-width: 0;
  overflow: hidden;
}

.node-card-flag {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  line-height: 1;
  background: none !important;
  border: none !important;
  padding: 0 !important;
}

.country-flag-svg {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 19px;
  height: 13px;
  border-radius: 2px;
  overflow: hidden;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.4);
  flex-shrink: 0;
  vertical-align: middle;
}

.country-flag-svg svg {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.node-card-top-line {
  display: flex;
  min-width: 0;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.node-title-main {
  font-size: 13px;
  font-weight: 500;
  color: #e6edf3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex: 1;
}

.xui-node-card.card-selected .node-title-main {
  color: #ffffff;
  font-weight: 600;
}

/* 仅在母本已有时展示暗橙微标 */
.tag-in-master {
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 3px;
  background: rgba(210, 153, 34, 0.15);
  color: #d29922;
  border: 1px solid rgba(210, 153, 34, 0.3);
  flex-shrink: 0;
}

.tag-landing-node {
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 3px;
  background: rgba(163, 113, 247, 0.16);
  color: #c4b5fd;
  border: 1px solid rgba(163, 113, 247, 0.38);
  flex-shrink: 0;
}

.role-filter-group {
  margin-left: 8px;
}

.drawer-landing-tip {
  font-size: 12px;
  line-height: 1.55;
  padding: 10px 12px;
  border-radius: 8px;
  background: rgba(163, 113, 247, 0.1);
  border: 1px solid rgba(163, 113, 247, 0.32);
  color: #d8b4fe;
}

.drawer-landing-tip code {
  padding: 1px 4px;
  border-radius: 4px;
  background: rgba(13, 17, 23, 0.55);
  color: #e9d5ff;
  font-size: 11px;
}

.node-card-bottom-line {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.node-proto-label {
  font-size: 11px;
  color: #8b949e;
  font-family: Consolas, Monaco, monospace;
}

.xui-node-card.card-selected .node-proto-label {
  color: #8b949e;
}

.node-metrics-tags {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

/* 速度标签 (无边框硬线，4px微圆角，与卡片沉稳融合) */
.node-delay-pill {
  font-size: 11px;
  font-weight: 500;
  padding: 1px 6px;
  border-radius: 4px;
  border: none;
  line-height: 1.4;
  white-space: nowrap;
}

.delay-fast {
  background: rgba(34, 197, 94, 0.08);
  color: #4ade80;
}

.delay-medium {
  background: rgba(245, 158, 11, 0.08);
  color: #fbbf24;
}

.delay-slow {
  background: rgba(239, 68, 68, 0.08);
  color: #f87171;
}

.delay-dead {
  background: rgba(148, 163, 184, 0.08);
  color: #94a3b8;
}

/* 选中角标 Check (沉稳对勾) */
.card-top-right {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

/* 内嵌式复选圈 (不溢出卡片，未选低调，选中自然) */
.circle-check-badge {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background-color: #2563eb;
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.filter-empty-tip {
  text-align: center;
  padding: 40px 0;
  color: #8b949e;
  font-size: 13px;
}

.xui-empty-guide {
  margin-top: 0;
  flex: 1;
  min-height: 430px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  box-sizing: border-box;
  padding: 40px 20px;
  background: #23252b;
  border: 1px dashed #2e323b;
  border-radius: 10px;
  text-align: center;
}

.guide-circle-icon {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: #2a2d36;
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto 16px;
}

.guide-title {
  margin: 0 0 8px;
  font-size: 15px;
  color: #f0f6fc;
}

.guide-desc {
  margin: 0;
  font-size: 13px;
  color: #8b949e;
}

/* ================= 抽屉与弹窗深度定制 (消除割裂感) ================= */
.drawer-layout-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.drawer-target-card {
  background: #1f2127;
  border: 1px solid #2e323b;
  border-radius: 8px;
  padding: 12px 16px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.target-title {
  font-size: 13px;
  color: #f0f6fc;
}

.target-num {
  font-size: 12px;
  color: #58a6ff;
}

.drawer-form-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.section-header-row {
  font-size: 13px;
  font-weight: 600;
  color: #cbd5e1;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-fast-links {
  display: flex;
  gap: 8px;
}

.fast-link {
  background: transparent;
  border: none;
  color: #58a6ff;
  font-size: 12px;
  cursor: pointer;
}

.fast-link:hover {
  text-decoration: underline;
}

.groups-select-scroll {
  background: #1a1b1f;
  border: 1px solid #2e323b;
  border-radius: 8px;
  padding: 12px;
  max-height: 250px;
  overflow-y: auto;
}

.checkbox-col-stack {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.group-row-item {
  padding: 2px 0;
}

.g-name-text {
  color: #f0f6fc;
  font-weight: 500;
  margin-right: 6px;
}

.g-type-text {
  color: #8b949e;
  font-size: 11px;
}

/* 抽屉单选框选项组严格左对齐 */
.radio-vertical-stack {
  display: flex !important;
  flex-direction: column !important;
  align-items: flex-start !important;
  justify-content: flex-start !important;
  gap: 12px !important;
  width: 100% !important;
  margin: 0 !important;
  padding: 0 !important;
}

:deep(.radio-vertical-stack .el-radio),
.radio-vertical-stack .el-radio {
  display: flex !important;
  align-items: flex-start !important;
  justify-content: flex-start !important;
  width: 100% !important;
  height: auto !important;
  margin: 0 !important;
  padding: 4px 0 !important;
  white-space: normal !important;
  cursor: pointer;
}

:deep(.radio-vertical-stack .el-radio .el-radio__input),
.radio-vertical-stack .el-radio .el-radio__input {
  margin-top: 2px !important;
  flex-shrink: 0 !important;
}

:deep(.radio-vertical-stack .el-radio .el-radio__label),
.radio-vertical-stack .el-radio .el-radio__label {
  padding-left: 8px !important;
  display: flex !important;
  flex-direction: column !important;
  align-items: flex-start !important;
  text-align: left !important;
  white-space: normal !important;
  flex: 1 !important;
}

.radio-main-txt {
  font-weight: 600;
  font-size: 13px;
  color: #f0f6fc;
  display: block;
  text-align: left;
  line-height: 1.4;
}

.radio-sub-txt {
  font-size: 12px;
  color: #8b949e;
  display: block;
  margin-top: 2px;
  line-height: 1.4;
  text-align: left;
}

.safe-callout-card {
  font-size: 12px;
  color: #8b949e;
  background: #1f2127;
  padding: 12px 14px;
  border-radius: 6px;
  border-left: 3px solid #d29922;
  line-height: 1.6;
}

.safe-callout-card code {
  color: #58a6ff;
}

.drawer-footer-row {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.tbl-name-label.is-active {
  color: #58a6ff;
  font-weight: 700;
}

/* 桌面端表格 vs 移动端卡片式自适应 */
.desktop-only-table {
  display: block;
}

.mobile-only-cards {
  display: none !important;
}

.profile-mobile-card-list {
  display: none;
  flex-direction: column;
  gap: 10px;
}

.profile-m-item {
  background: #23252b;
  border: 1px solid #30333d;
  border-radius: 8px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: all 0.2s ease;
}

.profile-m-item.is-current {
  border-color: #2563eb;
  background: rgba(37, 99, 235, 0.06);
}

.pmi-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.pmi-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
  color: #f1f5f9;
  font-size: 14px;
  min-width: 0;
  flex: 1;
}

.pmi-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.pmi-meta-tags {
  display: flex;
  gap: 6px;
  flex-shrink: 0;
}

.pmi-tag {
  background: #1a1b1f;
  border: 1px solid #333842;
  color: #94a3b8;
  font-size: 11px;
  padding: 2px 6px;
  border-radius: 4px;
}

.pmi-time-row {
  font-size: 11px;
  color: #64748b;
}

.pmi-actions-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  padding-top: 6px;
  border-top: 1px dashed rgba(255, 255, 255, 0.08);
}

.pmi-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  padding: 5px 8px;
  font-size: 12px;
  border-radius: 5px;
  border: 1px solid #333842;
  background: #2a2d36;
  color: #cbd5e1;
  cursor: pointer;
  transition: all 0.15s ease;
  flex: 1 1 auto;
  min-width: 50px;
  height: 32px;
  box-sizing: border-box;
}

.pmi-btn-edit {
  background: #2563eb !important;
  border-color: #3b82f6 !important;
  color: #ffffff !important;
  font-weight: 600;
  box-shadow: 0 0 8px rgba(37, 99, 235, 0.35);
  flex: 1.2 1 auto;
}

.pmi-btn-edit:hover {
  background: #1d4ed8 !important;
}

.pmi-btn-switch.active {
  background: rgba(16, 185, 129, 0.15);
  border-color: rgba(16, 185, 129, 0.4);
  color: #34d399;
}

.pmi-btn-danger:hover {
  background: rgba(239, 68, 68, 0.15);
  border-color: #ef4444;
  color: #f87171;
}

/* 常用源手机端卡片 */
.source-mobile-card-list {
  display: none;
  flex-direction: column;
  gap: 10px;
}

.source-m-item {
  background: #23252b;
  border: 1px solid #30333d;
  border-radius: 8px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.smi-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.smi-name {
  font-weight: 600;
  color: #f1f5f9;
  font-size: 13px;
}

.smi-notes {
  font-size: 11px;
  color: #94a3b8;
  background: #1a1b1f;
  padding: 2px 6px;
  border-radius: 4px;
}

.smi-url {
  font-size: 11px;
  color: #64748b;
  word-break: break-all;
  line-height: 1.4;
}

.smi-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  padding-top: 6px;
}

.smi-actions > * {
  flex: 1;
}

.smi-actions .pmi-btn {
  width: 100%;
  flex: 1;
  height: 32px;
}


.row-actions-flex {
  display: flex !important;
  align-items: center !important;
  justify-content: flex-end !important;
  gap: 8px !important;
  white-space: nowrap !important;
}

.row-actions-flex .el-button {
  margin: 0 !important;
  padding: 0 3px !important;
  font-size: 13px !important;
}

.curr-badge {
  font-size: 10px;
  background: #1f6feb;
  color: #ffffff;
  padding: 1px 5px;
  border-radius: 3px;
  margin-left: 6px;
}

.muted-text {
  color: #8b949e;
  font-size: 12px;
}

.backup-box-row {
  background: #1f2127;
  border: 1px solid #2e323b;
  border-radius: 6px;
  padding: 10px 14px;
}

.b-details {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
}

.b-title {
  font-family: Consolas, Monaco, monospace;
  color: #f0f6fc;
}

.b-filesize {
  color: #8b949e;
}

.upload-3x-panel {
  width: 100%;
}

/* ================= 提取进度弹窗 (3X-UI 暗黑高质感) ================= */
.fetch-progress-body {
  padding: 6px 0;
}

.progress-main-status {
  display: flex;
  align-items: center;
  gap: 16px;
  background: #1e2026;
  border: 1px solid #2d3039;
  border-radius: 8px;
  padding: 16px 18px;
  margin-bottom: 20px;
}

.status-icon-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: #252831;
  flex-shrink: 0;
}

.status-texts {
  flex: 1;
  min-width: 0;
}

.status-primary-title {
  font-size: 15px;
  font-weight: 600;
  color: #f0f6fc;
  margin-bottom: 4px;
}

.status-sub-msg {
  font-size: 12px;
  color: #94a3b8;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-all;
  max-height: 140px;
  overflow-y: auto;
}

/* 进度条 */
.progress-bar-container {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 20px;
}

.progress-track {
  flex: 1;
  height: 8px;
  background: #1a1b1f;
  border-radius: 4px;
  overflow: hidden;
  border: 1px solid #2e323b;
}

.progress-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.progress-fill.fill-active {
  background: linear-gradient(90deg, #2563eb, #38bdf8);
}

.progress-fill.fill-success {
  background: #22c55e;
}

.progress-fill.fill-error {
  background: #ef4444;
}

.progress-percent-label {
  font-size: 13px;
  font-weight: 600;
  font-family: Consolas, Monaco, monospace;
  color: #cbd5e1;
  min-width: 42px;
  text-align: right;
}

/* 实时数据统计卡片 */
.progress-stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
  margin-bottom: 20px;
}

.stat-mini-card {
  background: #1e2026;
  border: 1px solid #2d3039;
  border-radius: 6px;
  padding: 10px 12px;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.stat-mini-card .stat-num {
  font-size: 18px;
  font-weight: 700;
  color: #f0f6fc;
  font-family: Consolas, Monaco, monospace;
}

.stat-mini-card .stat-lbl {
  font-size: 11px;
  color: #8b949e;
}

/* 步骤指示列表 */
.progress-steps-list {
  background: #1e2026;
  border: 1px solid #2d3039;
  border-radius: 8px;
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.p-step-item {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: #64748b;
  transition: color 0.2s ease;
}

.step-indicator {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 10px;
  font-weight: 700;
  background: #252831;
  color: #64748b;
  border: 1px solid #333842;
  flex-shrink: 0;
}

.p-step-item.step-done {
  color: #cbd5e1;
}

.p-step-item.step-done .step-indicator {
  background: #14532d;
  color: #4ade80;
  border-color: #22c55e;
}

.p-step-item.step-active {
  color: #f0f6fc;
  font-weight: 500;
}

.p-step-item.step-active .step-indicator {
  background: #1e3a8a;
  color: #38bdf8;
  border-color: #3b82f6;
  animation: pulse-step 1.2s infinite;
}

.p-step-item.step-error {
  color: #f87171;
}

.p-step-item.step-error .step-indicator {
  background: #7f1d1d;
  color: #f87171;
  border-color: #ef4444;
}

@keyframes pulse-step {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.1); }
}

.dialog-footer-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.lan-pill-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: #1a1b1f;
  border: 1px solid #2e323b;
  border-radius: 6px;
  padding: 5px 10px;
  font-size: 12px;
  color: #8b949e;
  cursor: pointer;
  transition: all 0.15s ease;
  user-select: none;
  order: 2;
  margin-left: auto;
  margin-right: 12px;
}

.lan-pill-btn:hover {
  background: #252831;
  border-color: #3f4450;
  color: #cbd5e1;
}

.lan-live-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #3b82f6;
  box-shadow: 0 0 6px rgba(59, 130, 246, 0.5);
}

.lan-text {
  font-family: Consolas, Monaco, monospace;
  font-size: 11px;
}

/* ================= 远程上传弹窗 (SMB / FTP / WebDAV) ================= */
.remote-dialog-body {
  padding: 4px 0;
}

.remote-top-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  background: #1e2026;
  border: 1px solid #2d3039;
  border-radius: 8px;
  padding: 12px 16px;
  margin-bottom: 16px;
}

.remote-target-select-row,
.remote-preset-select-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.remote-target-select-row .r-label,
.remote-preset-select-row .r-label {
  white-space: nowrap !important;
  flex-shrink: 0 !important;
}

.target-profile-select {
  width: 140px !important;
}

.remote-preset-select {
  width: 140px !important;
}

.r-label {
  font-size: 12px;
  color: #8b949e;
}

.protocol-tabs-wrap {
  margin-bottom: 16px;
}

.protocol-tabs-group {
  display: flex;
  background: #1a1b1f;
  border: 1px solid #2e323b;
  border-radius: 6px;
  padding: 3px;
  gap: 4px;
}

.p-tab-btn {
  flex: 1;
  background: transparent;
  border: none;
  color: #8b949e;
  font-size: 12px;
  font-weight: 500;
  padding: 6px 10px;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.p-tab-btn:hover {
  color: #f0f6fc;
  background: #252831;
}

.p-tab-btn.active {
  color: #ffffff;
  background: #2563eb;
  font-weight: 600;
}

.remote-upload-form .el-form-item {
  margin-bottom: 14px;
}

.form-cols-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.form-cols-2-1 {
  display: grid;
  grid-template-columns: 2fr 1fr;
  gap: 12px;
}

.form-cols-3 {
  display: grid;
  grid-template-columns: 1fr 1fr 90px;
  gap: 12px;
}

.form-tip-line {
  font-size: 11px;
  color: #8b949e;
  margin-top: -6px;
  margin-bottom: 12px;
  line-height: 1.4;
}

.remote-options-box {
  background: #1e2026;
  border: 1px solid #2d3039;
  border-radius: 6px;
  padding: 10px 14px;
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.opt-row {
  display: flex;
  align-items: center;
}

.save-target-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
}

.opt-txt {
  font-size: 12px;
  color: #cbd5e1;
}


/* 桌面端默认隐藏手机端专属元素 */
.mobile-only-inline,
.mobile-profile-dot,
.mobile-fetch-opt-toggle,
.mobile-quick-stats-bar,
.mobile-sticky-import-bar {
  display: none;
}

.desktop-only-inline {
  display: inline;
}

/* ================= 移动端 / 手机端 UI 适配规范 (Scoped) ================= */
@media (max-width: 768px) {
  .desktop-only-inline {
    display: none !important;
  }

  .mobile-only-inline {
    display: inline !important;
  }

  .xui-app-container {
    overflow-x: hidden !important;
    width: 100% !important;
    max-width: 100vw !important;
  }

  .xui-app-container.has-mobile-sticky-bar {
    padding-bottom: 76px !important;
  }

  .desktop-only-table {
    display: none !important;
  }

  .mobile-only-cards {
    display: flex !important;
  }

  /* 弹窗中的 tabs 在手机端紧凑展示，减少左右箭头占位 */
  .xui-custom-tabs .el-tabs__item {
    padding: 0 10px !important;
    font-size: 13px !important;
  }

  .xui-custom-tabs .el-tabs__header {
    margin-bottom: 12px !important;
  }

  /* 顶部导航栏：精简为2行且取消吸顶遮挡，大幅释放首屏空间 */
  .xui-top-header {
    position: static !important;
    height: auto !important;
    min-height: 0 !important;
    padding: 12px 14px !important;
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: wrap !important;
    align-items: center !important;
    gap: 10px !important;
  }

  .header-brand-section {
    order: 1 !important;
    flex: 1 1 0 !important;
    min-width: 0 !important;
    width: auto !important;
    flex-direction: row !important;
    align-items: center !important;
    gap: 0 !important;
  }

  /* 隐藏与下拉框重复的"母本已载入"胶囊，消除冗余 */
  .status-pill-3x {
    display: none !important;
  }

  .profile-select-inline {
    width: 100% !important;
    display: flex !important;
    align-items: center !important;
    gap: 8px !important;
  }

  .mobile-profile-dot {
    display: inline-block !important;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background-color: #3fb950;
    box-shadow: 0 0 8px rgba(63, 185, 80, 0.75);
    flex-shrink: 0;
  }

  .profile-select-inline .inline-label {
    display: none !important;
  }

  .profile-select-inline .el-select {
    flex: 1 !important;
    min-width: 0 !important;
    width: auto !important;
  }

  .lan-pill-btn {
    order: 2 !important;
    width: auto !important;
    flex-shrink: 0 !important;
    justify-content: center !important;
    box-sizing: border-box !important;
    margin: 0 !important;
    padding: 5px 9px !important;
    height: 32px !important;
    border-radius: 8px !important;
  }

  .header-action-section {
    order: 3 !important;
    flex: 1 0 100% !important;
    width: 100% !important;
    display: flex !important;
    flex-direction: column !important;
    gap: 0 !important;
  }

  /* 顶部操作按钮保持单行清爽均分 */
  .header-nav-btns-row {
    width: 100% !important;
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    gap: 8px !important;
    overflow-x: auto !important;
    flex-wrap: nowrap !important;
    -webkit-overflow-scrolling: touch !important;
    scrollbar-width: none !important;
  }

  .header-nav-btns-row::-webkit-scrollbar {
    display: none !important;
  }

  .header-nav-btns-row .xui-nav-btn {
    flex: 1 1 0 !important;
    min-width: fit-content !important;
    justify-content: center !important;
    padding: 0 8px !important;
    font-size: 12.5px !important;
    white-space: nowrap !important;
    box-sizing: border-box !important;
    height: 36px !important;
    border-radius: 8px !important;
    background: #282b34 !important;
    border-color: #343946 !important;
  }

  /* 主工作区内边距与呼吸感 */
  .xui-main-content {
    padding: 14px 12px 24px !important;
    gap: 14px !important;
  }

  .xui-card-panel {
    border-radius: 12px !important;
  }

  /* 手机端轻量状态概览条 */
  .mobile-quick-stats-bar {
    display: flex !important;
    align-items: center;
    gap: 8px;
    overflow-x: auto;
    flex-wrap: nowrap;
    -webkit-overflow-scrolling: touch;
    scrollbar-width: none;
    padding: 2px 0;
  }

  .mobile-quick-stats-bar::-webkit-scrollbar {
    display: none;
  }

  .mqs-chip {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    height: 32px;
    padding: 0 12px;
    border-radius: 16px;
    background: #23252b;
    border: 1px solid #2e323c;
    color: #94a3b8;
    font-size: 12px;
    white-space: nowrap;
    flex-shrink: 0;
    cursor: pointer;
    transition: all 0.15s ease;
  }

  .mqs-chip strong {
    color: #f0f6fc;
    font-weight: 600;
  }

  .mqs-chip.mqs-chip-profile {
    color: #cbd5e1;
    border-color: #333b4d;
  }

  .mqs-chip.mqs-active-green {
    background: rgba(63, 185, 80, 0.12);
    border-color: rgba(63, 185, 80, 0.45);
    color: #4ade80;
  }

  .mqs-chip.mqs-active-green strong {
    color: #4ade80;
  }

  .mqs-chip.mqs-active {
    background: rgba(88, 166, 255, 0.14);
    border-color: rgba(88, 166, 255, 0.45);
    color: #79c0ff;
  }

  .mqs-chip.mqs-active strong {
    color: #79c0ff;
  }

  /* 工作区分割与指标栏 (手机端由上方轻量概览条替代4张指标卡片) */
  .xui-workspace-split {
    display: block !important;
  }

  .xui-metrics-sidebar {
    display: none !important;
  }

  /* 订阅提取控制卡片 */
  .panel-head-bar {
    padding: 12px 14px !important;
    flex-direction: column !important;
    align-items: stretch !important;
    gap: 10px !important;
  }

  .fetch-head-title-row {
    width: 100% !important;
    display: flex !important;
    align-items: center !important;
    justify-content: space-between !important;
    flex-wrap: nowrap !important;
    gap: 8px !important;
  }

  .mobile-fetch-opt-toggle {
    display: inline-flex !important;
    align-items: center;
    gap: 4px;
    height: 28px;
    padding: 0 10px;
    border-radius: 14px;
    background: #1d2028;
    border: 1px solid #323642;
    color: #94a3b8;
    font-size: 12px;
    cursor: pointer;
    flex-shrink: 0;
    transition: all 0.15s ease;
  }

  .mobile-fetch-opt-toggle.active {
    background: rgba(37, 99, 235, 0.16);
    border-color: rgba(59, 130, 246, 0.5);
    color: #60a5fa;
  }

  .panel-head-title-flex {
    flex-wrap: wrap !important;
    gap: 6px !important;
  }

  .panel-head-right {
    width: 100% !important;
    flex-direction: column !important;
    align-items: stretch !important;
    gap: 8px !important;
  }

  .panel-head-right:not(.has-mobile-settings-open):not(:has(.quick-source-wrap)) {
    display: none !important;
  }

  .test-url-selector-wrap.mobile-collapsed {
    display: none !important;
  }

  .test-url-selector-wrap,
  .quick-source-wrap {
    width: 100% !important;
    display: flex !important;
    align-items: center !important;
    justify-content: space-between !important;
    gap: 8px !important;
  }

  .test-url-selector-wrap .quick-src-label {
    min-width: 78px !important;
    white-space: nowrap !important;
    flex-shrink: 0 !important;
    font-size: 12px !important;
    color: #8b949e !important;
    margin-right: 0 !important;
  }

  .quick-source-wrap .quick-src-label {
    display: none !important;
  }

  .test-url-selector-wrap .el-select,
  .quick-source-wrap .el-select,
  .header-test-select,
  .header-source-select {
    flex: 1 !important;
    width: auto !important;
    max-width: 100% !important;
  }

  .panel-head-right .xui-primary-btn {
    width: 100% !important;
    justify-content: center !important;
  }

  .panel-inner-body {
    padding: 14px !important;
  }

  .fetch-action-bar {
    flex-direction: column !important;
    gap: 10px !important;
  }

  .fetch-input-group {
    width: 100% !important;
    display: flex !important;
    align-items: center !important;
    gap: 8px !important;
  }

  .fetch-input-field {
    flex: 1 !important;
    min-width: 0 !important;
    width: auto !important;
  }

  .fetch-input-field .el-input {
    width: 100% !important;
  }

  .fetch-input-field .el-input__wrapper {
    height: 40px !important;
    border-radius: 8px !important;
  }

  .fetch-paste-btn {
    width: 40px !important;
    min-width: 40px !important;
    height: 40px !important;
    padding: 0 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    flex-shrink: 0 !important;
    background: #2a2d36 !important;
    border: 1px solid #353945 !important;
    border-radius: 8px !important;
    box-shadow: none !important;
    color: #cbd5e1 !important;
  }

  .fetch-paste-btn .el-icon {
    font-size: 18px !important;
    margin: 0 !important;
  }

  .fetch-paste-btn:hover,
  .fetch-paste-btn:active {
    color: #58a6ff !important;
    border-color: #3b82f6 !important;
    background: rgba(88, 166, 255, 0.14) !important;
  }

  .fetch-submit-btn {
    width: 100% !important;
    justify-content: center !important;
    height: 42px !important;
    border-radius: 8px !important;
    font-size: 14px !important;
  }

  .panel-note-line {
    flex-direction: column !important;
    align-items: flex-start !important;
    gap: 6px !important;
  }

  .quick-sources-bar {
    width: 100% !important;
    overflow-x: auto !important;
    flex-wrap: nowrap !important;
    -webkit-overflow-scrolling: touch !important;
    padding-bottom: 6px !important;
  }

  .quick-sources-bar .src-chip-btn {
    flex-shrink: 0 !important;
  }

  /* 节点池操作栏：精简为搜索行 + 排序/勾选同行，导入按钮移至底部吸底栏 */
  .node-pool-panel .panel-head-actions {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: wrap !important;
    align-items: center !important;
    gap: 8px !important;
    width: 100% !important;
  }

  .node-pool-panel .pool-search-input {
    order: 1 !important;
    flex: 1 0 100% !important;
    width: 100% !important;
  }

  .node-pool-panel .pool-sort-group {
    order: 2 !important;
    flex: 0 0 auto !important;
    width: auto !important;
  }

  .node-pool-panel .pool-select-group {
    order: 3 !important;
    flex: 1 1 auto !important;
    width: auto !important;
  }

  .node-pool-panel .desktop-import-btn {
    display: none !important;
  }

  .node-pool-panel .role-filter-group {
    margin-left: 0 !important;
    width: 100% !important;
    margin-top: 4px !important;
  }

  .xui-mini-btn-group {
    display: flex !important;
    border-radius: 7px !important;
  }

  .xui-mini-btn-group .m-btn {
    flex: 1 !important;
    text-align: center !important;
    padding: 6px 6px !important;
    font-size: 11.5px !important;
    white-space: nowrap !important;
  }

  .protocol-tabs-group {
    width: 100% !important;
    overflow-x: auto !important;
    flex-wrap: nowrap !important;
    -webkit-overflow-scrolling: touch !important;
    padding-bottom: 6px !important;
  }

  .protocol-tabs-group .p-tab-btn {
    flex-shrink: 0 !important;
    padding: 5px 10px !important;
    font-size: 12px !important;
  }

  /* 节点卡片网格单列流动，留白舒展且选中态清晰 */
  .xui-nodes-grid {
    grid-template-columns: 1fr !important;
    gap: 10px !important;
  }

  .xui-node-card {
    padding: 12px 14px !important;
    border-radius: 10px !important;
    min-height: 64px !important;
  }

  .xui-node-card.card-selected {
    border-color: rgba(59, 130, 246, 0.65) !important;
    background-color: rgba(37, 99, 235, 0.09) !important;
  }

  /* 空白引导在手机端适当紧凑，避免占据整屏 */
  .xui-empty-guide {
    min-height: 220px !important;
    padding: 28px 18px !important;
    border-radius: 12px !important;
  }

  /* 手机端母本卡片按钮 2 行规整栅格排布 */
  .pmi-actions-row {
    display: grid !important;
    grid-template-columns: repeat(6, 1fr) !important;
    gap: 6px !important;
  }

  .pmi-actions-row > :nth-child(1),
  .pmi-actions-row > :nth-child(2) {
    grid-column: span 3 !important;
  }

  .pmi-actions-row > :nth-child(n+3) {
    grid-column: span 2 !important;
  }

  .pmi-actions-row .pmi-btn {
    width: 100% !important;
    min-width: 0 !important;
    height: 34px !important;
    border-radius: 7px !important;
  }

  /* 远程上传弹窗顶部选择栏在手机端铺满 */
  .remote-top-bar {
    flex-direction: column !important;
    align-items: stretch !important;
    gap: 10px !important;
    padding: 12px !important;
  }

  .remote-target-select-row,
  .remote-preset-select-row {
    width: 100% !important;
  }

  .target-profile-select,
  .remote-preset-select {
    flex: 1 !important;
    width: auto !important;
  }

  /* 手机端底部吸底导入栏 */
  .mobile-sticky-import-bar {
    display: flex !important;
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 120;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 14px calc(10px + env(safe-area-inset-bottom, 0px));
    background: rgba(24, 26, 32, 0.94);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border-top: 1px solid #303543;
    box-shadow: 0 -4px 20px rgba(0, 0, 0, 0.45);
  }

  .msi-left {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .msi-count {
    font-size: 13px;
    color: #cbd5e1;
  }

  .msi-count strong {
    color: #60a5fa;
    font-size: 15px;
    margin: 0 2px;
  }

  .msi-clear-btn {
    background: transparent;
    border: 1px solid #353a47;
    color: #94a3b8;
    font-size: 12px;
    padding: 4px 10px;
    border-radius: 6px;
    cursor: pointer;
  }

  .msi-import-btn {
    height: 38px !important;
    padding: 0 18px !important;
    border-radius: 8px !important;
    font-size: 13.5px !important;
  }
}

@media (max-width: 480px) {
  .header-nav-btns-row {
    gap: 6px !important;
  }

  .header-nav-btns-row .xui-nav-btn {
    padding: 0 6px !important;
    font-size: 11.5px !important;
    gap: 4px !important;
  }
}

.remote-footer-vertical {
  display: flex;
  flex-direction: column;
  gap: 10px;
  width: 100%;
}

.remote-footer-row1 {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
}

.remote-test-conn-btn,
.remote-cancel-btn {
  flex: 1;
  height: 38px;
  justify-content: center;
  font-size: 13px;
}

.remote-confirm-upload-btn {
  width: 100%;
  height: 40px;
  justify-content: center;
  font-size: 14px;
  font-weight: 500;
}

/* 策略组关联域名规则样式 */
.group-rules-section {
  margin-top: 14px;
  padding: 12px;
  background-color: #16181d;
  border: 1px solid #282d38;
  border-radius: 8px;
  box-sizing: border-box;
  width: 100%;
}

.rules-section-header {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-bottom: 10px;
}

.rules-section-title {
  font-size: 13px;
  font-weight: 600;
  color: #e2e8f0;
}

.rules-section-tip {
  font-size: 11px;
  color: #64748b;
}

.rules-list-container {
  max-height: 140px;
  overflow-y: auto;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
  padding: 6px;
  background-color: #121316;
  border-radius: 6px;
  border: 1px solid #1f232b;
  min-height: 42px;
  align-items: center;
  box-sizing: border-box;
  width: 100%;
}

.rules-empty-note {
  font-size: 12px;
  color: #475569;
  padding: 10px 12px;
  box-sizing: border-box;
  width: 100%;
  text-align: center;
  background-color: #121316;
  border-radius: 6px;
  border: 1px dashed #282d38;
  margin-bottom: 10px;
}

.rule-item-chip {
  display: inline-flex;
  align-items: center;
  background-color: #1c2128;
  border: 1px solid #30363d;
  border-radius: 4px;
  padding: 2px 6px;
  gap: 6px;
  font-size: 12px;
}

.rule-type-badge {
  font-size: 10px;
  font-weight: 700;
  padding: 1px 4px;
  border-radius: 3px;
  background-color: rgba(59, 130, 246, 0.15);
  color: #60a5fa;
  font-family: Consolas, Monaco, monospace;
}

.rule-payload-text {
  color: #cbd5e1;
  max-width: 200px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: Consolas, Monaco, monospace;
}

.rule-del-btn {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0 2px;
  font-size: 14px;
  line-height: 1;
  transition: color 0.15s ease;
}

.rule-del-btn:hover {
  color: #ef4444;
}

.rule-add-bar {
  display: flex;
  align-items: center;
  gap: 8px;
}

/* 策略组卡片整卡拖拽样式 */
.z-group-card.is-card-dragging {
  opacity: 0.45;
  border: 1px dashed #3b82f6 !important;
  transform: scale(0.985);
}

.z-group-card.is-card-drop-target {
  border-color: #3b82f6 !important;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.35) !important;
}

.z-card-drag-handle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 15px;
  color: #64748b;
  cursor: grab;
  user-select: none;
  margin-right: 6px;
  padding: 0 3px;
  border-radius: 4px;
  transition: all 0.15s ease;
}

.z-card-drag-handle:hover {
  color: #60a5fa;
  background-color: rgba(96, 165, 250, 0.15);
}

.z-card-drag-handle:active {
  cursor: grabbing;
}

/* 未测与测速中延迟状态 */
.delay-none {
  background-color: rgba(148, 163, 184, 0.1) !important;
  color: #64748b !important;
  border-color: rgba(148, 163, 184, 0.2) !important;
  cursor: pointer;
}

.delay-testing {
  background-color: rgba(59, 130, 246, 0.15) !important;
  color: #60a5fa !important;
  border-color: rgba(59, 130, 246, 0.3) !important;
  cursor: wait;
}


/* 要添加到的策略组选择区 */
.target-groups-select-section {
  margin-top: 14px;
  border-top: 1px solid #242936;
  padding-top: 12px;
}

.tg-section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.tg-section-title {
  font-size: 13px;
  font-weight: 500;
  color: #e2e8f0;
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.tg-count-badge {
  font-size: 11px;
  background: rgba(33, 89, 211, 0.2);
  color: #60a5fa;
  padding: 1px 7px;
  border-radius: 10px;
  font-weight: 600;
}

.tg-quick-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.tg-link-btn {
  background: transparent;
  border: none;
  color: #38bdf8;
  font-size: 12px;
  cursor: pointer;
  padding: 2px 4px;
  transition: all 0.15s ease;
}

.tg-link-btn:hover {
  color: #93c5fd;
  text-decoration: underline;
}

.tg-checkbox-scroll {
  max-height: 140px;
  overflow-y: auto;
  background: rgba(0, 0, 0, 0.22);
  border: 1px solid #282d3b;
  border-radius: 8px;
  padding: 8px 12px;
}

.tg-checkbox-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 6px 12px;
}

.tg-cb-label {
  font-size: 12px;
  color: #cbd5e1;
  max-width: 130px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tg-empty-tip {
  padding: 16px;
  text-align: center;
  color: #64748b;
  font-size: 12px;
}

/* 所属策略组胶囊悬停交互效果 */
.groups-included-pill.clickable {
  cursor: pointer !important;
  user-select: none;
  transition: all 0.18s ease !important;
}

.groups-included-pill.clickable:hover {
  background-color: rgba(33, 89, 211, 0.22) !important;
  border-color: #2159d3 !important;
  color: #60a5fa !important;
  transform: translateY(-1px);
}

.groups-included-pill.clickable:active {
  transform: translateY(0);
}

/* 单节点增减策略组弹窗 */
.node-groups-dialog .el-dialog__body {
  padding: 16px 20px !important;
}

.node-meta-banner {
  display: flex;
  align-items: center;
  gap: 12px;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid #242936;
  border-radius: 8px;
  padding: 10px 14px;
  margin-bottom: 14px;
}

.nmb-type-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 3px 8px;
  border-radius: 4px;
  background: rgba(33, 89, 211, 0.25);
  color: #60a5fa;
  border: 1px solid rgba(96, 165, 250, 0.35);
  letter-spacing: 0.5px;
}

.nmb-info {
  flex: 1;
  min-width: 0;
}

.nmb-name {
  font-size: 13px;
  font-weight: 600;
  color: #f1f5f9;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nmb-server {
  font-size: 11px;
  color: #64748b;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin-top: 2px;
}

.ng-action-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.ng-quick-btns {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ng-btn-text {
  background: transparent;
  border: none;
  color: #38bdf8;
  font-size: 12px;
  cursor: pointer;
  padding: 2px 4px;
  transition: color 0.15s ease;
}

.ng-btn-text:hover {
  color: #93c5fd;
  text-decoration: underline;
}

.ng-list-scroll {
  max-height: 300px;
  overflow-y: auto;
  border: 1px solid #242936;
  border-radius: 8px;
  background: rgba(0, 0, 0, 0.22);
}

.ng-group-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.05);
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.ng-group-row:last-child {
  border-bottom: none;
}

.ng-group-row:hover {
  background-color: rgba(255, 255, 255, 0.04);
}



.ng-row-main {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.ng-row-name {
  font-size: 13px;
  font-weight: 500;
  color: #e2e8f0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ng-row-type {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 3px;
  background: rgba(255, 255, 255, 0.08);
  color: #94a3b8;
  text-transform: uppercase;
}

.ng-row-meta {
  font-size: 11px;
  color: #64748b;
  flex-shrink: 0;
}

.ng-empty-tip {
  padding: 30px;
  text-align: center;
  color: #64748b;
  font-size: 12px;
}

.ng-footer-summary {
  margin-top: 10px;
  font-size: 12px;
  color: #94a3b8;
  text-align: right;
}

.ng-footer-summary strong {
  color: #38bdf8;
}

/* 批量/单选节点编辑弹窗 */
.active-edit-btn {
  background: #2563eb !important;
  color: #ffffff !important;
  border-color: #3b82f6 !important;
  box-shadow: 0 0 10px rgba(37, 99, 235, 0.35) !important;
  font-weight: 500 !important;
}

.active-edit-btn:hover {
  background: #1d4ed8 !important;
  border-color: #60a5fa !important;
}

.batch-edit-dialog .el-dialog__body {
  padding: 16px 22px !important;
}

.be-node-preview {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid #242936;
  border-radius: 8px;
  padding: 10px 14px;
  margin-bottom: 16px;
}

.be-preview-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.be-preview-title {
  font-size: 13px;
  font-weight: 600;
  color: #f1f5f9;
}

.be-preview-count {
  font-size: 11px;
  color: #38bdf8;
  background: rgba(56, 189, 248, 0.1);
  padding: 1px 7px;
  border-radius: 10px;
}

.be-tags-scroll {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-height: 80px;
  overflow-y: auto;
}

.be-node-tag {
  font-size: 11px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.1);
  color: #cbd5e1;
  padding: 2px 8px;
  border-radius: 4px;
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.be-more-tag {
  font-size: 11px;
  color: #94a3b8;
  padding: 2px 4px;
  font-style: italic;
}

.be-section {
  margin-bottom: 18px;
}

.be-section-label {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.be-section-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.be-label-text {
  font-size: 13px;
  font-weight: 600;
  color: #f1f5f9;
}

.be-label-tip {
  font-size: 11px;
  color: #94a3b8;
}

.be-mode-selector {
  display: flex;
  align-items: center;
}

.be-mode-tip {
  font-size: 12px;
  color: #94a3b8;
  background: rgba(33, 89, 211, 0.08);
  border: 1px dashed rgba(96, 165, 250, 0.25);
  border-radius: 6px;
  padding: 6px 12px;
  margin-bottom: 10px;
  line-height: 1.5;
}

.be-mode-tip strong {
  color: #60a5fa;
}

</style>

<!-- 全局重载 Element Plus 弹窗与表格，彻底消除图3图4的割裂感 -->
<style>
/* ================= 全局 3X-UI 暗黑科技滚动条规范 (告别原生浅灰大粗条) ================= */
* {
  scrollbar-width: thin;
  scrollbar-color: #2b303d rgba(0, 0, 0, 0.2);
}

::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}

::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.2);
  border-radius: 4px;
}

::-webkit-scrollbar-thumb {
  background: #2c3240;
  border-radius: 4px;
  border: 1px solid rgba(255, 255, 255, 0.04);
  transition: all 0.2s ease;
}

::-webkit-scrollbar-thumb:hover {
  background: #2563eb;
  box-shadow: 0 0 10px rgba(37, 99, 235, 0.6);
}

::-webkit-scrollbar-corner {
  background: transparent;
}

/* 弹窗容器暗黑化 */
.el-dialog {
  background-color: #23252b !important;
  border: 1px solid #2e323b !important;
  border-radius: 12px !important;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.7) !important;
}

.el-dialog__header {
  border-bottom: 1px solid #2a2d36 !important;
  padding: 16px 22px !important;
  margin-right: 0 !important;
}

.el-dialog__title {
  color: #f0f6fc !important;
  font-size: 15px !important;
  font-weight: 600 !important;
}

.el-dialog__body {
  padding: 20px 22px !important;
  color: #cbd5e1 !important;
}

.el-dialog__footer {
  border-top: 1px solid #2a2d36 !important;
  padding: 14px 22px !important;
}

/* 抽屉容器暗黑化 */
.el-drawer {
  background-color: #23252b !important;
  border-left: 1px solid #2e323b !important;
  box-shadow: -10px 0 30px rgba(0, 0, 0, 0.6) !important;
}

.el-drawer__header {
  border-bottom: 1px solid #2a2d36 !important;
  margin-bottom: 0 !important;
  padding: 18px 24px !important;
  color: #f0f6fc !important;
  font-size: 15px !important;
  font-weight: 600 !important;
}

.el-drawer__body {
  padding: 22px 24px !important;
}

/* 抽屉内单选组及各选项严格左对齐，去除默认居中与右侧外边距 */
.el-drawer .radio-vertical-stack {
  display: flex !important;
  flex-direction: column !important;
  align-items: flex-start !important;
  justify-content: flex-start !important;
  gap: 12px !important;
  width: 100% !important;
  margin: 0 !important;
  padding: 0 !important;
}

.el-drawer .radio-vertical-stack .el-radio {
  display: flex !important;
  align-items: flex-start !important;
  justify-content: flex-start !important;
  width: 100% !important;
  height: auto !important;
  margin: 0 !important;
  padding: 4px 0 !important;
  white-space: normal !important;
}

.el-drawer .radio-vertical-stack .el-radio .el-radio__input {
  margin-top: 2px !important;
  flex-shrink: 0 !important;
}

.el-drawer .radio-vertical-stack .el-radio .el-radio__label {
  padding-left: 8px !important;
  display: flex !important;
  flex-direction: column !important;
  align-items: flex-start !important;
  text-align: left !important;
  white-space: normal !important;
  flex: 1 !important;
}

/* 表格深度定制 (消除图3图4表格割裂感) */
.el-table {
  background-color: transparent !important;
  --el-table-border-color: #2a2d36 !important;
  --el-table-header-bg-color: #282b33 !important;
  --el-table-row-hover-bg-color: #292c34 !important;
}

.el-table th.el-table__cell {
  background-color: #282b33 !important;
  color: #8b949e !important;
  font-weight: 600 !important;
  border-bottom: 1px solid #2a2d36 !important;
}

.el-table td.el-table__cell {
  background-color: #23252b !important;
  color: #cbd5e1 !important;
  border-bottom: 1px solid #2a2d36 !important;
}

.el-table--striped .el-table__body tr.el-table__row--striped td.el-table__cell {
  background-color: #282b33 !important;
}

/* Tabs 标签页定制 */
.el-tabs__item {
  color: #8b949e !important;
  font-weight: 500 !important;
}

.el-tabs__item.is-active {
  color: #38bdf8 !important;
  font-weight: 600 !important;
}

.el-tabs__active-bar {
  background-color: #2563eb !important;
}

.el-tabs__nav-wrap::after {
  background-color: #2a2d36 !important;
}

/* 上传框定制 */
.el-upload-dragger {
  background-color: #1a1b1f !important;
  border: 1px dashed #2e323b !important;
  border-radius: 8px !important;
}

.el-upload-dragger:hover {
  border-color: #2563eb !important;
}

.el-upload__text {
  color: #8b949e !important;
}

.el-upload__text em {
  color: #38bdf8 !important;
}

/* 表单输入框暗黑定制 */
.el-input__wrapper {
  background-color: #1a1b1f !important;
  box-shadow: 0 0 0 1px #2e323b inset !important;
}

.el-input__wrapper.is-focus {
  box-shadow: 0 0 0 1px #2563eb inset !important;
}

.el-textarea__inner {
  background-color: #1a1b1f !important;
  color: #cbd5e1 !important;
  border: 1px solid #2e323b !important;
  border-radius: 6px !important;
}

.el-textarea__inner:focus {
  border-color: #2563eb !important;
}

/* ================= Docker 容器安全认证与初始化界面 ================= */
.auth-fullscreen-container {
  min-height: 100vh;
  width: 100vw;
  background-color: #0c0e12;
  background-image: 
    radial-gradient(circle at 50% 15%, rgba(37, 99, 235, 0.16), transparent 45%),
    radial-gradient(circle at 80% 80%, rgba(16, 185, 129, 0.05), transparent 35%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  box-sizing: border-box;
}

.auth-glass-card {
  width: 100%;
  max-width: 440px;
  background-color: rgba(22, 25, 32, 0.9);
  backdrop-filter: blur(20px);
  border: 1px solid rgba(255, 255, 255, 0.09);
  border-radius: 18px;
  padding: 38px 36px 32px 36px;
  box-shadow: 
    0 24px 60px rgba(0, 0, 0, 0.7),
    0 0 1px 1px rgba(255, 255, 255, 0.05);
  animation: authCardFadeIn 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}

@keyframes authCardFadeIn {
  from {
    opacity: 0;
    transform: translateY(14px) scale(0.98);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

.auth-card-header {
  text-align: center;
  margin-bottom: 26px;
}

.auth-badge-docker {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background-color: rgba(37, 99, 235, 0.12);
  border: 1px solid rgba(37, 99, 235, 0.3);
  color: #60a5fa;
  font-size: 11px;
  font-weight: 600;
  padding: 3px 10px;
  border-radius: 20px;
  margin-bottom: 14px;
}

.live-dot-blue {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: #3b82f6;
  box-shadow: 0 0 8px #3b82f6;
}

.live-dot-green {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: #10b981;
  box-shadow: 0 0 8px #10b981;
}

.auth-title {
  color: #f8fafc;
  font-size: 20px;
  font-weight: 700;
  margin: 0 0 8px 0;
  letter-spacing: -0.3px;
}

.auth-desc {
  color: #94a3b8;
  font-size: 13px;
  line-height: 1.5;
  margin: 0;
}

.auth-form {
  margin-top: 20px;
}

.auth-form .el-form-item {
  margin-bottom: 18px;
}

.auth-form .el-form-item__label {
  color: #cbd5e1 !important;
  font-size: 13px !important;
  font-weight: 500 !important;
  padding-bottom: 6px !important;
}

.auth-error-banner {
  background-color: rgba(239, 68, 68, 0.12);
  border: 1px solid rgba(239, 68, 68, 0.3);
  color: #fca5a5;
  font-size: 12px;
  padding: 8px 12px;
  border-radius: 6px;
  margin-bottom: 16px;
  text-align: center;
}

.auth-submit-btn {
  width: 100%;
  height: 42px;
  background-color: #2563eb;
  border: none;
  border-radius: 8px;
  color: #ffffff;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  box-shadow: 0 4px 14px rgba(37, 99, 235, 0.35);
  transition: all 0.15s ease;
  margin-top: 8px;
}

.auth-submit-btn:hover:not(:disabled) {
  background-color: #1d4ed8;
  box-shadow: 0 6px 18px rgba(37, 99, 235, 0.5);
}

.auth-submit-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  box-shadow: none;
}

.auth-footer-tip {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  color: #64748b;
  font-size: 11px;
  line-height: 1.4;
  margin-top: 20px;
}

.tip-dot {
  color: #3b82f6;
  font-size: 14px;
  line-height: 1;
}

.danger-hover:hover {
  background-color: rgba(239, 68, 68, 0.15) !important;
  color: #ef4444 !important;
  border-color: rgba(239, 68, 68, 0.3) !important;
}

/* ================= 母本可视化与源码编辑器 (3X-UI 暗黑科技定制) ================= */
.xui-editor-dialog {
  border-radius: 14px !important;
  background-color: #17191e !important;
  border: 1px solid #2b303c !important;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.7) !important;
}

.xui-editor-dialog .el-dialog__header {
  padding: 18px 28px 16px 28px !important;
  border-bottom: 1px solid #242832 !important;
  margin-right: 0 !important;
}

.xui-editor-dialog .el-dialog__title {
  color: #f1f5f9 !important;
  font-size: 16px !important;
  font-weight: 600 !important;
}

.xui-dialog-custom-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-right: 36px;
}

.custom-dialog-title {
  color: #f1f5f9;
  font-size: 16px;
  font-weight: 600;
}

.custom-dialog-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.dialog-fullscreen-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  font-size: 12px;
  background-color: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.14);
  color: #cbd5e1;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.dialog-fullscreen-btn:hover {
  background-color: rgba(0, 122, 204, 0.25);
  border-color: #007acc;
  color: #38bdf8;
}

.dialog-fullscreen-btn.active {
  background-color: #007acc;
  border-color: #007acc;
  color: #ffffff;
}

/* 全屏状态下的弹窗样式 */
.xui-editor-dialog.is-dialog-fullscreen {
  border-radius: 0 !important;
  border: none !important;
  margin: 0 !important;
}

.xui-editor-dialog.is-dialog-fullscreen .el-dialog__body {
  height: calc(100vh - 120px) !important;
  max-height: calc(100vh - 120px) !important;
  display: flex !important;
  flex-direction: column !important;
}

.xui-editor-dialog.is-dialog-fullscreen .editor-main-container {
  height: 100% !important;
  flex: 1 1 auto !important;
}

.xui-editor-dialog.is-dialog-fullscreen .editor-yaml-layout {
  height: calc(100% - 40px) !important;
  flex: 1 1 auto !important;
  display: flex !important;
  flex-direction: column !important;
}

.xui-editor-dialog.is-dialog-fullscreen .vscode-editor-window {
  height: 100% !important;
  flex: 1 1 auto !important;
}

.xui-editor-dialog .el-dialog__body {
  padding: 22px 28px !important;
  background-color: #131519 !important;
}

.xui-editor-dialog .el-dialog__footer {
  padding: 16px 28px 18px 28px !important;
  border-top: 1px solid #242832 !important;
}

.editor-main-container {
  min-height: 580px;
  display: flex;
  flex-direction: column;
}

/* 顶部标签栏 */
.editor-tabs-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
  padding-bottom: 16px;
  border-bottom: 1px solid #242832;
}

.editor-segmented-tabs {
  display: inline-flex;
  background-color: #1a1d24;
  padding: 4px;
  border-radius: 8px;
  border: 1px solid #282d38;
  gap: 4px;
}

.editor-tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 7px 16px;
  border-radius: 6px;
  background: transparent;
  border: none;
  color: #94a3b8;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s ease;
}

.editor-tab-btn:hover {
  color: #e2e8f0;
  background-color: rgba(255, 255, 255, 0.04);
}

.editor-tab-btn.active {
  background-color: #2563eb;
  color: #ffffff;
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(37, 99, 235, 0.4);
}

.tab-count-badge {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 10px;
  background-color: rgba(255, 255, 255, 0.15);
  color: inherit;
}

.editor-meta-pill-group {
  display: flex;
  align-items: center;
  gap: 10px;
}

.editor-meta-pill {
  display: inline-flex;
  align-items: center;
  background-color: #1e222a;
  border: 1px solid #2c323f;
  color: #94a3b8;
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 6px;
}

/* 内容面板通用布局 */
.editor-tab-content-pane {
  display: flex;
  flex-direction: column;
}

/* 提取节点卡片池：国家/地区筛选页签 */
.country-filter-tabs-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
  padding: 2px 0;
}

.country-pill-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 11px;
  border-radius: 6px;
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  border: 1px solid #2a3447;
  background: #171c26;
  color: #94a3b8;
  transition: all 0.18s ease;
  user-select: none;
}

.country-pill-tab:hover {
  background: #1f2736;
  color: #f1f5f9;
  border-color: #3e4d69;
}

.country-pill-tab.active {
  background: #2159d3;
  color: #ffffff;
  border-color: #2159d3;
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(33, 89, 211, 0.35);
}

.country-pill-tab.mismatch-tab,
.source-pill-tab.mismatch-tab {
  border-color: rgba(210, 153, 34, 0.4);
  color: #eab308;
  background: rgba(210, 153, 34, 0.08);
}

.country-pill-tab.mismatch-tab:hover,
.source-pill-tab.mismatch-tab:hover {
  background: rgba(210, 153, 34, 0.16);
  border-color: rgba(234, 179, 8, 0.6);
  color: #fde047;
}

.country-pill-tab.mismatch-tab.active,
.source-pill-tab.mismatch-tab.active {
  background: #b45309;
  border-color: #d97706;
  color: #ffffff;
  box-shadow: 0 2px 8px rgba(217, 119, 6, 0.35);
}

.country-tab-flag {
  display: inline-flex;
  align-items: center;
  width: 16px;
  height: 12px;
  border-radius: 2px;
  overflow: hidden;
  flex-shrink: 0;
}

.country-tab-flag svg {
  width: 100%;
  height: 100%;
  display: block;
}

.country-tab-emoji {
  font-size: 12px;
  line-height: 1;
}

.country-tab-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 17px;
  min-width: 17px;
  padding: 0 5px;
  border-radius: 9px;
  font-size: 11px;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.08);
  color: #94a3b8;
}

.country-pill-tab.active .country-tab-badge {
  background: rgba(255, 255, 255, 0.22);
  color: #ffffff;
}

.node-mismatch-pill {
  font-size: 10px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(210, 153, 34, 0.16);
  color: #eab308;
  border: 1px solid rgba(210, 153, 34, 0.38);
  margin-right: 6px;
  white-space: nowrap;
}

.node-delay-pill.clickable-delay {
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  transition: filter 0.15s ease, transform 0.15s ease;
}

.node-delay-pill.clickable-delay:hover {
  filter: brightness(1.18);
  transform: translateY(-0.5px);
}

.node-probe-failed-pill {
  font-size: 10px;
  font-weight: 500;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(148, 163, 184, 0.12);
  color: #94a3b8;
  border: 1px solid rgba(148, 163, 184, 0.25);
  margin-right: 6px;
  white-space: nowrap;
}

.country-probe-btn {
  margin-left: auto;
  border-color: rgba(56, 189, 248, 0.38) !important;
  color: #38bdf8 !important;
  background: rgba(56, 189, 248, 0.08) !important;
}

.country-probe-btn:hover:not(:disabled) {
  background: rgba(56, 189, 248, 0.18) !important;
  border-color: rgba(56, 189, 248, 0.65) !important;
  color: #7dd3fc !important;
}

.country-probe-btn:disabled {
  opacity: 0.65;
  cursor: wait;
}

.country-fix-btn {
  margin-left: auto;
  border-color: rgba(234, 179, 8, 0.55) !important;
  color: #fde047 !important;
  background: rgba(217, 119, 6, 0.22) !important;
  font-weight: 600 !important;
}

.country-fix-btn:hover {
  background: rgba(217, 119, 6, 0.36) !important;
  border-color: #facc15 !important;
  color: #ffffff !important;
  box-shadow: 0 2px 10px rgba(217, 119, 6, 0.35);
}

.editor-source-tabs-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
  padding: 2px 0;
}

.source-pill-tab {
  display: inline-flex;
  align-items: center;
  height: 32px;
  padding: 0 12px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  border: 1px solid #2a3447;
  background: #171c26;
  color: #94a3b8;
  transition: all 0.2s ease;
  user-select: none;
}

.source-pill-tab:hover {
  background: #1f2736;
  color: #f1f5f9;
  border-color: #3e4d69;
}

.source-pill-tab.active {
  background: #2159d3;
  color: #ffffff;
  border-color: #2159d3;
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(33, 89, 211, 0.35);
}

.source-pill-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 18px;
  min-width: 18px;
  padding: 0 6px;
  border-radius: 9px;
  font-size: 11px;
  font-weight: 600;
  margin-left: 6px;
  background: rgba(255, 255, 255, 0.08);
  color: #94a3b8;
  transition: all 0.2s ease;
}

.source-pill-tab:hover .source-pill-badge {
  background: rgba(255, 255, 255, 0.12);
  color: #f1f5f9;
}

.source-pill-tab.active .source-pill-badge {
  background: rgba(255, 255, 255, 0.22);
  color: #ffffff;
}

.editor-toolbar-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 18px;
  gap: 14px;
}

.editor-toolbar-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.editor-toolbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.tb-count-text {
  font-size: 12px;
  color: #64748b;
}

.editor-empty-tip {
  grid-column: 1 / -1;
  text-align: center;
  color: #64748b;
  font-size: 13px;
  padding: 60px 20px;
}

/* 策略组 Zashboard 2列网格 */
.zashboard-groups-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
  max-height: calc(82vh - 220px);
  overflow-y: auto;
  padding: 4px 10px 4px 4px;
}

.zashboard-groups-grid::-webkit-scrollbar,
.proxies-cards-grid::-webkit-scrollbar,
.z-card-chips-container::-webkit-scrollbar,
.add-nodes-scroll-area::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}

.zashboard-groups-grid::-webkit-scrollbar-track,
.proxies-cards-grid::-webkit-scrollbar-track,
.z-card-chips-container::-webkit-scrollbar-track,
.add-nodes-scroll-area::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.25);
  border-radius: 4px;
}

.zashboard-groups-grid::-webkit-scrollbar-thumb,
.proxies-cards-grid::-webkit-scrollbar-thumb,
.z-card-chips-container::-webkit-scrollbar-thumb,
.add-nodes-scroll-area::-webkit-scrollbar-thumb {
  background: #2c3240;
  border-radius: 4px;
  border: 1px solid rgba(255, 255, 255, 0.04);
  transition: all 0.2s ease;
}

.zashboard-groups-grid::-webkit-scrollbar-thumb:hover,
.proxies-cards-grid::-webkit-scrollbar-thumb:hover,
.z-card-chips-container::-webkit-scrollbar-thumb:hover,
.add-nodes-scroll-area::-webkit-scrollbar-thumb:hover {
  background: #2563eb;
  box-shadow: 0 0 10px rgba(37, 99, 235, 0.6);
}

@media (max-width: 1080px) {
  .zashboard-groups-grid {
    grid-template-columns: 1fr;
  }
}

.z-group-card {
  background-color: #1a1d24;
  border: 1px solid #282d38;
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  height: 310px;
  box-sizing: border-box;
  transition: all 0.2s ease;
  overflow: hidden;
}

.z-group-card:hover {
  border-color: #3b4252;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4);
}

.z-card-header {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 13px 18px;
  background-color: #1e222b;
  border-bottom: 1px solid #282d38;
}

.z-header-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 1;
  min-width: 0;
}

.z-group-name {
  font-size: 14px;
  font-weight: 600;
  color: #f1f5f9;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 220px;
}

.z-type-pill {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.z-type-pill.type-select {
  background-color: rgba(37, 99, 235, 0.2);
  color: #60a5fa;
  border: 1px solid rgba(37, 99, 235, 0.4);
}

.z-type-pill.type-url-test {
  background-color: rgba(16, 185, 129, 0.2);
  color: #34d399;
  border: 1px solid rgba(16, 185, 129, 0.4);
}

.z-type-pill.type-fallback {
  background-color: rgba(245, 158, 11, 0.2);
  color: #fbbf24;
  border: 1px solid rgba(245, 158, 11, 0.4);
}

.z-type-pill.type-load-balance {
  background-color: rgba(168, 85, 247, 0.2);
  color: #c084fc;
  border: 1px solid rgba(168, 85, 247, 0.4);
}

.z-node-count-badge {
  font-size: 11px;
  color: #94a3b8;
  background-color: rgba(255, 255, 255, 0.05);
  padding: 2px 7px;
  border-radius: 4px;
  white-space: nowrap;
}

.z-header-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.z-action-btn {
  background-color: #262b36;
  border: 1px solid #363c4a;
  color: #cbd5e1;
  padding: 4px 8px;
  border-radius: 6px;
  font-size: 12px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  transition: all 0.15s ease;
}

.z-action-btn:hover {
  background-color: #323846;
  color: #ffffff;
  border-color: #4a5264;
}

.z-action-btn.primary {
  background-color: rgba(37, 99, 235, 0.15);
  border-color: rgba(37, 99, 235, 0.35);
  color: #60a5fa;
}

.z-action-btn.primary:hover {
  background-color: #2563eb;
  color: #ffffff;
}

.z-action-btn.danger {
  color: #94a3b8;
}

.z-action-btn.danger:hover {
  background-color: rgba(239, 68, 68, 0.2);
  color: #ef4444;
  border-color: rgba(239, 68, 68, 0.4);
}

.z-card-submeta {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 6px 18px;
  background-color: rgba(0, 0, 0, 0.18);
  border-bottom: 1px solid #232731;
  font-size: 11px;
  color: #64748b;
}

.z-meta-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 240px;
}

.z-card-chips-container {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 12px 14px 14px 14px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-content: flex-start;
  box-sizing: border-box;
}

.z-card-chips-container::-webkit-scrollbar {
  width: 6px;
}

.z-card-chips-container::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.15);
  border-radius: 3px;
}

.z-card-chips-container::-webkit-scrollbar-thumb {
  background: #363d4d;
  border-radius: 3px;
}

.z-card-chips-container::-webkit-scrollbar-thumb:hover {
  background: #4b5568;
}

.z-node-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background-color: #232731;
  border: 1px solid #333845;
  border-radius: 6px;
  padding: 4px 8px;
  font-size: 12px;
  color: #e2e8f0;
  cursor: grab;
  user-select: none;
  transition: all 0.15s ease;
}

.z-node-chip:hover {
  background-color: #2c3240;
  border-color: #475166;
}

.z-node-chip:active {
  cursor: grabbing;
}

.z-node-chip.is-dragging {
  opacity: 0.35;
  border-style: dashed;
  border-color: #3b82f6;
}

.z-node-chip.is-drop-target {
  border-color: #3b82f6 !important;
  background-color: rgba(59, 130, 246, 0.15) !important;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.3);
}

.z-drag-handle {
  color: #64748b;
  font-size: 11px;
  line-height: 1;
}

.z-node-chip:hover .z-drag-handle {
  color: #94a3b8;
}

.z-proto-tag {
  font-size: 10px;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 4px;
  text-transform: uppercase;
  letter-spacing: 0.3px;
}

.z-proto-tag.proto-vless {
  background-color: rgba(168, 85, 247, 0.2);
  color: #c084fc;
}

.z-proto-tag.proto-hysteria2 {
  background-color: rgba(6, 182, 212, 0.2);
  color: #22d3ee;
}

.z-proto-tag.proto-vmess {
  background-color: rgba(37, 99, 235, 0.2);
  color: #60a5fa;
}

.z-proto-tag.proto-ss {
  background-color: rgba(16, 185, 129, 0.2);
  color: #34d399;
}

.z-proto-tag.proto-trojan {
  background-color: rgba(245, 158, 11, 0.2);
  color: #fbbf24;
}

.z-proto-tag.proto-direct {
  background-color: rgba(59, 130, 246, 0.2);
  color: #93c5fd;
}

.z-proto-tag.proto-reject {
  background-color: rgba(239, 68, 68, 0.2);
  color: #f87171;
}

.z-proto-tag.proto-group {
  background-color: rgba(236, 72, 153, 0.2);
  color: #f472b6;
}

.z-proto-tag.proto-node, .z-proto-tag.proto-custom, .z-proto-tag.proto-proxy {
  background-color: rgba(148, 163, 184, 0.2);
  color: #cbd5e1;
}

.z-chip-name {
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.z-chip-del-btn {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  font-size: 13px;
  padding: 0 2px;
  line-height: 1;
  border-radius: 2px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.z-chip-del-btn:hover {
  color: #ef4444;
  background-color: rgba(239, 68, 68, 0.2);
}

.z-add-chip-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background-color: transparent;
  border: 1px dashed #3a4150;
  border-radius: 6px;
  padding: 4px 10px;
  font-size: 12px;
  color: #64748b;
  cursor: pointer;
  transition: all 0.15s ease;
}

.z-add-chip-btn:hover {
  border-color: #3b82f6;
  color: #60a5fa;
  background-color: rgba(59, 130, 246, 0.08);
}

.z-empty-group-tip {
  width: 100%;
  text-align: center;
  color: #64748b;
  font-size: 12px;
  padding: 24px 10px;
}

/* 节点卡片列表网格 */
.proxies-cards-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
  max-height: calc(82vh - 220px);
  overflow-y: auto;
  padding: 4px;
}

.editor-node-card {
  background-color: #1a1d24;
  border: 1px solid #282d38;
  border-radius: 10px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  transition: border-color 0.18s ease, box-shadow 0.18s ease, transform 0.15s ease;
  cursor: pointer;
  user-select: none;
  position: relative;
}

.editor-node-card:hover {
  border-color: #3b4252;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
}

/* 选中样式为卡片边框#2159d3描边 */
.editor-node-card.is-selected {
  border: 1.5px solid #2159d3 !important;
  box-shadow: 0 0 0 1px #2159d3, 0 6px 20px rgba(33, 89, 211, 0.28) !important;
}

.danger-btn {
  color: #f87171 !important;
  border-color: rgba(239, 68, 68, 0.35) !important;
  background-color: rgba(239, 68, 68, 0.08) !important;
  transition: all 0.15s ease;
}

.danger-btn:hover {
  background-color: rgba(239, 68, 68, 0.2) !important;
  border-color: #ef4444 !important;
  color: #fca5a5 !important;
}

.danger-btn.active-delete-btn {
  background-color: #dc2626 !important;
  border-color: #ef4444 !important;
  color: #ffffff !important;
  font-weight: 600;
  box-shadow: 0 0 12px rgba(220, 38, 38, 0.45);
}

.danger-btn.active-delete-btn:hover {
  background-color: #b91c1c !important;
}

.selected-count-pill {
  color: #38bdf8;
  font-weight: 600;
  margin-left: 4px;
}

.tb-fast-link {
  background: transparent;
  border: none;
  color: #58a6ff;
  font-size: 12px;
  cursor: pointer;
  padding: 0 4px;
  text-decoration: underline;
  transition: opacity 0.15s ease;
}

.tb-fast-link:hover {
  opacity: 0.8;
}

.n-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.n-card-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.n-icon-btn {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 4px;
  border-radius: 4px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s ease;
}

.n-icon-btn.edit:hover {
  color: #60a5fa;
  background-color: rgba(96, 165, 250, 0.15);
}

.n-icon-btn.delete:hover {
  color: #ef4444;
  background-color: rgba(239, 68, 68, 0.15);
}

.n-card-title {
  font-size: 14px;
  font-weight: 600;
  color: #f1f5f9;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.n-card-server {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #94a3b8;
  font-family: Consolas, Monaco, monospace;
}
.n-card-location {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #94a3b8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.n-card-location .loc-icon {
  font-size: 13px;
  color: #38bdf8;
  flex-shrink: 0;
}

.n-card-location .loc-flag {
  font-size: 14px;
  line-height: 1;
  flex-shrink: 0;
}

.n-card-location .loc-text {
  font-size: 12px;
  font-weight: 500;
  color: #e2e8f0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}


.country-flag-svg {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 12px;
  border-radius: 2px;
  overflow: hidden;
  box-shadow: 0 0 1px rgba(0, 0, 0, 0.4);
  flex-shrink: 0;
  vertical-align: middle;
}

.country-flag-svg svg {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.node-loc-flag-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 1px 3px;
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.07);
  line-height: 1;
  flex-shrink: 0;
  cursor: default;
}

.xui-node-card.card-selected .node-loc-flag-badge {
  background: rgba(96, 165, 250, 0.15);
  border-color: rgba(96, 165, 250, 0.3);
}
.node-proto-wrapper {
  display: flex;
  align-items: center;
  gap: 6px;
  overflow: hidden;
}

.node-loc-badge {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 11px;
  color: #94a3b8;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.06);
  padding: 1px 6px;
  border-radius: 4px;
  white-space: nowrap;
  font-weight: 500;
}

.xui-node-card.card-selected .node-loc-badge {
  background: rgba(96, 165, 250, 0.15);
  border-color: rgba(96, 165, 250, 0.3);
  color: #93c5fd;
}


.server-icon {
  font-size: 13px;
  color: #64748b;
}

.server-text {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.n-card-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 2px;
  padding-top: 8px;
  border-top: 1px solid #232731;
}

.n-card-footer .node-delay-pill {
  margin-left: auto;
}

.groups-included-pill {
  display: inline-flex;
  align-items: center;
  font-size: 11px;
  color: #64748b;
  background-color: rgba(255, 255, 255, 0.04);
  padding: 2px 8px;
  border-radius: 4px;
  border: 1px solid #282d38;
}

.node-protocol-tag {
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 4px;
  font-weight: 600;
  text-transform: uppercase;
}

.node-protocol-tag.proto-hysteria2 {
  background-color: rgba(6, 182, 212, 0.2);
  color: #22d3ee;
  border: 1px solid rgba(6, 182, 212, 0.3);
}

.node-protocol-tag.proto-vless {
  background-color: rgba(168, 85, 247, 0.2);
  color: #c084fc;
  border: 1px solid rgba(168, 85, 247, 0.3);
}

.node-protocol-tag.proto-vmess {
  background-color: rgba(37, 99, 235, 0.2);
  color: #60a5fa;
  border: 1px solid rgba(37, 99, 235, 0.3);
}

.node-protocol-tag.proto-ss {
  background-color: rgba(16, 185, 129, 0.2);
  color: #34d399;
  border: 1px solid rgba(16, 185, 129, 0.3);
}

.node-protocol-tag.proto-trojan {
  background-color: rgba(245, 158, 11, 0.2);
  color: #fbbf24;
  border: 1px solid rgba(245, 158, 11, 0.3);
}

/* YAML 源码面板 */
.editor-yaml-layout {
  display: flex;
  flex-direction: column;
  min-height: 560px;
}

.yaml-toolbar-tip {
  font-size: 12px;
  color: #64748b;
  margin-bottom: 12px;
}

/* 底部操作条 */
.editor-footer-flex {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}

.footer-callout .f-tip {
  font-size: 12px;
  color: #64748b;
}

/* 添加节点弹窗布局 */
.add-nodes-modal-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.add-nodes-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.quick-pick-btns {
  display: flex;
  align-items: center;
  gap: 6px;
}

.btn-xs {
  height: 26px !important;
  font-size: 11px !important;
  padding: 0 8px !important;
}

.add-nodes-scroll-area {
  max-height: 420px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-right: 4px;
}

.node-category-section {
  background-color: #17191e;
  border: 1px solid #262a34;
  border-radius: 8px;
  padding: 10px 14px;
}

.cat-title {
  font-size: 12px;
  font-weight: 600;
  color: #94a3b8;
  margin-bottom: 8px;
}

.cat-checkbox-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 6px;
}

.node-select-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 5px 8px;
  border-radius: 6px;
  background-color: #1f232b;
  border: 1px solid #2a2e38;
  font-size: 12px;
  color: #cbd5e1;
  cursor: pointer;
  transition: all 0.15s ease;
  user-select: none;
}

.node-select-item:hover:not(.already-in) {
  background-color: #262c37;
  border-color: #3b4455;
}

.node-select-item.selected {
  background-color: rgba(37, 99, 235, 0.15);
  border-color: #2563eb;
  color: #93c5fd;
}

.node-select-item.already-in {
  opacity: 0.5;
  cursor: not-allowed;
  background-color: rgba(0, 0, 0, 0.2);
}

.select-item-name {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.already-badge {
  font-size: 10px;
  color: #64748b;
  margin-left: auto;
}

.btn-sm {
  height: 28px !important;
  font-size: 12px !important;
  padding: 0 10px !important;
}

/* ================= 移动端 / 手机端 UI 适配规范 (Global Dialogs & Editor) ================= */
@media (max-width: 768px) {
  /* 国家/地区筛选页签 & 编辑器订阅源页签：改为单行横向滑动，告别多行堆叠杂乱 */
  .country-filter-tabs-bar,
  .editor-source-tabs-bar {
    flex-wrap: nowrap !important;
    overflow-x: auto !important;
    -webkit-overflow-scrolling: touch !important;
    scrollbar-width: none !important;
    gap: 6px !important;
    padding: 2px 0 6px !important;
    margin-bottom: 10px !important;
  }

  .country-filter-tabs-bar::-webkit-scrollbar,
  .editor-source-tabs-bar::-webkit-scrollbar {
    display: none !important;
  }

  .country-pill-tab,
  .source-pill-tab {
    flex-shrink: 0 !important;
    height: 30px !important;
    padding: 0 11px !important;
    font-size: 12px !important;
    border-radius: 15px !important;
  }

  .country-probe-btn,
  .country-fix-btn {
    margin-left: 0 !important;
    flex-shrink: 0 !important;
  }

  /* 全局弹窗宽度自适应全屏微留白 */
  .el-dialog,
  .xui-custom-dialog,
  .fetch-progress-dialog,
  .remote-upload-dialog {
    width: 94vw !important;
    max-width: 94vw !important;
    margin: 12px auto !important;
    border-radius: 12px !important;
  }

  /* 母本编辑弹窗在手机端宽度 100vw 彻底自适应，解决太窄与遮挡问题 */
  .xui-editor-dialog {
    width: 100vw !important;
    max-width: 100vw !important;
    height: 100vh !important;
    height: 100dvh !important;
    max-height: 100vh !important;
    max-height: 100dvh !important;
    margin: 0 !important;
    top: 0 !important;
    border-radius: 0 !important;
    border: none !important;
    display: flex !important;
    flex-direction: column !important;
  }

  .xui-editor-dialog .el-dialog__header {
    padding: 12px 14px !important;
  }

  .xui-editor-dialog .xui-dialog-custom-header {
    padding-right: 28px !important;
  }

  .xui-editor-dialog .custom-dialog-title {
    font-size: 14.5px !important;
    max-width: 220px !important;
  }

  /* 手机端母本编辑器本就是全屏，隐藏多余的全屏切换按钮 */
  .xui-editor-dialog .dialog-fullscreen-btn {
    display: none !important;
  }

  .xui-editor-dialog .el-dialog__body {
    padding: 12px 12px !important;
    flex: 1 1 auto !important;
    max-height: none !important;
    overflow-y: auto !important;
    display: flex !important;
    flex-direction: column !important;
  }

  .xui-editor-dialog .editor-main-container {
    min-height: 0 !important;
    flex: 1 1 auto !important;
    display: flex !important;
    flex-direction: column !important;
  }

  .xui-editor-dialog .editor-tab-content-pane {
    flex: 1 1 auto !important;
    min-height: 0 !important;
  }

  .xui-editor-dialog .editor-yaml-layout {
    flex: 1 1 auto !important;
    min-height: 0 !important;
    display: flex !important;
    flex-direction: column !important;
  }

  .xui-editor-dialog .vscode-editor-window {
    flex: 1 1 auto !important;
    height: calc(100dvh - 175px) !important;
    min-height: 360px !important;
  }

  .xui-editor-dialog .yaml-toolbar-tip {
    display: none !important;
  }

  .xui-editor-dialog .el-dialog__footer {
    padding: 10px 14px calc(10px + env(safe-area-inset-bottom, 0px)) !important;
  }

  .el-dialog__header {
    padding: 14px 16px !important;
  }

  .el-dialog__title {
    font-size: 15px !important;
  }

  .el-dialog__body {
    padding: 14px 16px !important;
    max-height: 76vh !important;
    overflow-y: auto !important;
  }

  .el-dialog__footer {
    padding: 10px 16px !important;
  }

  /* 弹窗抽屉全屏适配 */
  .el-drawer,
  .xui-custom-drawer {
    width: 100% !important;
    max-width: 100vw !important;
  }

  /* 表单多列在手机端自动转单列 */
  .form-cols-2,
  .form-cols-3 {
    display: flex !important;
    flex-direction: column !important;
    gap: 6px !important;
  }

  .el-form-item {
    margin-bottom: 12px !important;
  }

  /* 母本可视化编辑器弹窗移动端适配 */
  .editor-tabs-bar {
    flex-direction: column !important;
    align-items: stretch !important;
    gap: 8px !important;
    margin-bottom: 12px !important;
    padding-bottom: 10px !important;
  }

  .editor-segmented-tabs {
    display: flex !important;
    width: 100% !important;
    box-sizing: border-box !important;
  }

  .editor-tab-btn {
    flex: 1 !important;
    justify-content: center !important;
    padding: 8px 4px !important;
    font-size: 12px !important;
    gap: 4px !important;
  }

  .tab-count-badge {
    font-size: 10px !important;
    padding: 1px 5px !important;
  }

  .editor-meta-pill-group {
    display: none !important;
  }

  .editor-toolbar-row {
    flex-direction: column !important;
    align-items: stretch !important;
    gap: 8px !important;
    margin-bottom: 10px !important;
  }

  .editor-toolbar-left {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: wrap !important;
    align-items: center !important;
    gap: 6px 10px !important;
  }

  .editor-toolbar-left .el-input {
    flex: 1 0 100% !important;
    width: 100% !important;
  }

  /* 编辑器工具栏右侧按钮改为单行并排，告别 3 个巨型按钮垂直堆叠 */
  .editor-toolbar-right {
    width: 100% !important;
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    gap: 8px !important;
  }

  .editor-toolbar-right > button,
  .editor-toolbar-right > span {
    flex: 1 1 0 !important;
  }

  .editor-toolbar-right button {
    width: 100% !important;
    height: 34px !important;
    justify-content: center !important;
    padding: 0 8px !important;
    font-size: 12px !important;
    white-space: nowrap !important;
  }

  /* 策略组 Zashboard 手机端单列铺满，取消嵌套双滚动条 */
  .zashboard-groups-grid {
    grid-template-columns: 1fr !important;
    gap: 12px !important;
    max-height: none !important;
    overflow: visible !important;
    padding-right: 0 !important;
  }

  .z-group-card {
    height: auto !important;
    min-height: 0 !important;
    max-height: none !important;
    border-radius: 10px !important;
  }

  /* 触摸屏隐藏拖拽句柄，减少视觉干扰 */
  .z-card-drag-handle,
  .z-drag-handle {
    display: none !important;
  }

  .z-card-header {
    padding: 10px 12px !important;
    flex-wrap: wrap !important;
    gap: 8px !important;
  }

  .z-header-left {
    flex: 1 1 100% !important;
    gap: 6px !important;
    justify-content: flex-start !important;
  }

  .z-group-name {
    max-width: 180px !important;
    font-size: 13.5px !important;
  }

  .z-node-count-badge {
    margin-left: auto !important;
  }

  .z-header-actions {
    width: 100% !important;
    justify-content: flex-end !important;
    gap: 6px !important;
    margin-top: 0 !important;
    padding-top: 6px !important;
    border-top: 1px dashed rgba(255, 255, 255, 0.06) !important;
  }

  .z-action-btn {
    padding: 5px 8px !important;
    font-size: 11.5px !important;
  }

  .z-card-submeta {
    padding: 6px 12px !important;
    font-size: 11px !important;
    gap: 8px !important;
    flex-wrap: wrap !important;
  }

  .z-card-chips-container {
    padding: 10px 12px !important;
    gap: 6px !important;
    max-height: 240px !important;
  }

  .z-node-chip {
    padding: 4px 8px !important;
    font-size: 11.5px !important;
    max-width: 100% !important;
  }

  .z-chip-name {
    max-width: 180px !important;
  }

  /* 节点列表网格手机端单列，取消嵌套双滚动条 */
  .proxies-cards-grid {
    grid-template-columns: 1fr !important;
    gap: 10px !important;
    max-height: none !important;
    overflow: visible !important;
  }

  .editor-node-card {
    padding: 12px 14px !important;
    border-radius: 10px !important;
  }

  .editor-footer-flex {
    flex-direction: column !important;
    gap: 8px !important;
    align-items: stretch !important;
  }

  .footer-callout {
    display: none !important;
  }

  .editor-footer-flex .footer-btns {
    display: flex !important;
    gap: 10px !important;
    width: 100% !important;
  }

  .editor-footer-flex .footer-btns button {
    flex: 1 !important;
    height: 38px !important;
    justify-content: center !important;
    margin-left: 0 !important;
  }

  /* 添加节点弹窗手机端 */
  .add-nodes-toolbar {
    flex-direction: column !important;
    align-items: stretch !important;
    gap: 8px !important;
  }

  .add-nodes-toolbar .el-input {
    width: 100% !important;
  }

  .quick-pick-btns {
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 6px !important;
  }

  .quick-pick-btns button {
    flex: 1 !important;
    text-align: center !important;
  }

  .cat-checkbox-grid {
    grid-template-columns: 1fr !important;
    gap: 4px !important;
  }

  .add-nodes-scroll-area {
    max-height: 52vh !important;
  }

  /* 登录与初始化页面手机端 */
  .auth-fullscreen-container {
    padding: 16px 12px !important;
  }

  .auth-glass-card {
    padding: 24px 18px !important;
    border-radius: 14px !important;
  }

  .auth-title {
    font-size: 18px !important;
  }

  .auth-desc {
    font-size: 12.5px !important;
  }

  .auth-submit-btn {
    height: 44px !important;
    font-size: 13.5px !important;
  }

  /* 表格在移动端优化 */
  .xui-custom-table {
    font-size: 12px !important;
  }

  .upload-3x-panel .el-upload-dragger {
    padding: 20px 10px !important;
  }
}

/* 要添加到的策略组选择区 */
</style>
