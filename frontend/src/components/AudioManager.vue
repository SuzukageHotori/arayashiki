<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElButton } from 'element-plus'
import { ChevronRight, Disc3, Headphones } from 'lucide-vue-next'
import VisibilitySwitch from './VisibilitySwitch.vue'
import { adminRequest, setVisibility } from '../lib/admin'
import { audioLabels, extension, fileUrl, stem, uploadAudio } from '../lib/audio'
import { novelId, parseTags, prepareNovelImage } from '../lib/novels'

const props = defineProps({ library: { type: String, required: true }, canPublish: Boolean })
const music = props.library === 'music'
const labels = audioLabels[props.library]
const audioFormats = ['mp3', 'wav', 'flac']
const uploadFormats = [...audioFormats, 'lrc', 'vtt']
const acceptedFiles = uploadFormats.map(format => '.' + format).join(',')
const emit = defineEmits(['denied'])
const root = '/admin/' + props.library
const works = ref(null)
const work = ref(null)
const busy = ref(false)
const jobs = ref([])
const reuseSource = ref(null)
const baseline = ref('')
const notice = ref('')
const error = ref('')
const providers = ref(['rustfs'])
const storageNames = { rustfs: 'RustFS', r2: 'R2' }
const storageState = ref({ storage: 'rustfs', migration: null })
const storageChoice = ref('rustfs')
const storageLocked = ref(false)
const path = computed(() => root + '/' + work.value?.id)
const dirty = computed(() => work.value && JSON.stringify(work.value) !== baseline.value)
const movingStorage = computed(() => ['queued', 'copying'].includes(storageState.value.migration?.state))
const storageTarget = computed(() => storageState.value.storage === 'r2' ? 'rustfs' : 'r2')
const r2Available = computed(() => providers.value.includes('r2'))
const reuseTargets = computed(() => {
  const subtitle = reuseSource.value
  if (!subtitle) return []
  return work.value.folders.map((folder) => ({
    folder,
    tracks: folder.tracks.filter((track) => canAssign(track, subtitle)),
  })).filter(({ tracks }) => tracks.length)
})

function allowLeave() {
  return !busy.value && (!dirty.value || window.confirm('还有未保存的编辑，确定离开吗？'))
}
defineExpose({ allowLeave })

function beforeUnload(event) {
  if (busy.value || dirty.value) event.preventDefault()
}
async function run(action) {
  if (busy.value) return
  busy.value = true
  notice.value = error.value = ''
  try {
    await action()
  } catch (e) {
    error.value = e instanceof TypeError ? '连接失败，请稍后重试' : e.message
    if ([401, 403].includes(e.status)) emit('denied')
  } finally {
    busy.value = false
  }
}
async function list() {
  const [items, options] = await Promise.all([adminRequest(root), adminRequest(root + '/storage-options')])
  works.value = items
  providers.value = options.providers
  work.value = null
  jobs.value = []
}
function edit(item) {
  reuseSource.value = null
  const { storage = 'rustfs', migration = null, ...content } = item
  storageState.value = { storage, migration }
  storageChoice.value = storage
  storageLocked.value = false
  work.value = { ...content, tags: (content.tags ?? []).join('，') }
  if (!music) {
    work.value.voice_actors = (item.voice_actors ?? []).join('，')
    work.value.rj_code = item.rj_code ?? ''
  }
  baseline.value = JSON.stringify(work.value)
  jobs.value = []
  error.value = notice.value = ''
}
function openWork(item) {
  return run(async () => edit(item.deleting ? item : await adminRequest(root + '/' + item.id)))
}
function canDelete(item) {
  return item.revision != null && (item.state === 'draft' || props.canPublish)
}
function removeWork(item) {
  if (!window.confirm(`永久删除《${item.title}》？草稿、已发布内容、音频、${labels.lyrics}和图片都会一并删除，无法恢复。`)) return
  return run(async () => {
    await adminRequest(root + '/' + item.id + '?revision=' + item.revision, 'DELETE')
    works.value = (works.value ?? []).filter(entry => entry.id !== item.id)
    work.value = null
    jobs.value = []
    notice.value = `《${item.title}》及其文件已删除`
  })
}
function create() {
  edit({ id: novelId(), title: '', ...(music ? { artist: '' } : {}), summary: '', tags: [], cover: null, gallery: [], folders: [],
    revision: null, state: 'draft', visible: true })
  addFolder()
  baseline.value = JSON.stringify(work.value)
}
function addFolder() {
  const count = work.value.folders.length
  const title = music ? 'Disc ' + (count + 1) : (count ? '' : '正篇')
  work.value.folders.push({ id: novelId(), title, tracks: [], pending: [] })
}
function move(items, index, step) {
  items.splice(index + step, 0, items.splice(index, 1)[0])
}
function removeFolder(index) {
  const group = work.value.folders[index]
  if ((group.tracks.length || group.pending.length) && !window.confirm(`移除此${labels.folder}及里面的${labels.track}和${labels.lyrics}？`)) return
  jobs.value = jobs.value.filter((job) => job.folder !== group.id)
  work.value.folders.splice(index, 1)
}
function moveTrack(group, index, id) {
  const to = work.value.folders.find((item) => item.id === id)
  to.tracks.push(group.tracks.splice(index, 1)[0])
}
function changeVisibility(visible) {
  return run(async () => {
    await setVisibility(path.value, work.value, visible)
    baseline.value = JSON.stringify({ ...JSON.parse(baseline.value), visible })
    notice.value = labels.unit + (visible ? '已设为显示' : '已设为隐藏')
  })
}
function migrateStorage() {
  const target = storageTarget.value
  if (!window.confirm(`把该${labels.unit}的全部文件迁移到 ${storageNames[target]}？迁移完成后，新上传的文件也会保存到这里。`)) return
  return run(async () => {
    storageState.value = await adminRequest(path.value + '/storage', 'POST', { storage: target })
  })
}

watch(() => movingStorage.value && work.value?.id, (id, _, onCleanup) => {
  if (!id) return
  let active = true
  let timer
  async function poll() {
    try {
      const status = await adminRequest(root + '/' + id + '/storage')
      if (!active) return
      const previous = storageState.value.storage
      storageState.value = status
      if (status.storage !== previous) notice.value = `文件已迁移到 ${storageNames[status.storage]}`
    } catch (e) {
      if (!active) return
      if ([401, 403].includes(e.status)) {
        emit('denied')
        return
      }
      if (e.status === 404) {
        storageState.value = { ...storageState.value, migration: null }
        error.value = e.message
        return
      }
    }
    if (movingStorage.value) timer = setTimeout(poll, 2000)
  }
  timer = setTimeout(poll, 1000)
  onCleanup(() => {
    active = false
    clearTimeout(timer)
  })
})

function save(action) {
  return run(async () => {
    const { title, summary, tags, cover, gallery, folders, revision } = work.value
    if (!title.trim() || folders.some((folder) => !folder.title.trim() ||
        folder.tracks.some((track) => !track.title.trim()))) throw new Error(`请填写${labels.unit}、${labels.folder}和${labels.track}名称`)
    if (action === 'publish') {
      if (!folders.some((folder) => folder.tracks.length)) throw new Error('发布前请至少上传一条' + labels.track)
      if (folders.some((folder) => folder.pending.length)) throw new Error('请先配对或移除尚未分配的' + labels.lyrics)
    }
    const tagsList = parseTags(tags)
    if (tagsList.length > 24 || tagsList.some((tag) => Array.from(tag).length > 30))
      throw new Error('最多填写 24 个标签，每个标签不超过 30 字')
    const metadata = music ? { artist: work.value.artist.trim() } :
      { voice_actors: parseTags(work.value.voice_actors), rj_code: work.value.rj_code.trim() }
    if (!music && metadata.rj_code && !/^[RV]J[0-9]+$/i.test(metadata.rj_code))
      throw new Error('DLSITE 号应以 RJ 或 VJ 开头，后接数字，例如 RJ01234567 或 VJ01002074')
    if (!music && (metadata.voice_actors.length > 24 || metadata.voice_actors.some(name => Array.from(name).length > 30)))
      throw new Error('最多填写 24 位声优，每个名字不超过 30 字')
    const { storage, migration, ...result } = await adminRequest(path.value, 'PUT', {
      title, ...metadata, summary, tags: tagsList, cover, gallery, folders, revision, action,
      ...(revision === null ? { storage: storageChoice.value } : {}),
    })
    storageState.value = { storage, migration }
    Object.assign(work.value, result, { tags: result.tags.join('，') })
    if (!music) work.value.voice_actors = result.voice_actors.join('，')
    baseline.value = JSON.stringify(work.value)
    notice.value = action === 'publish' ? labels.unit + '已发布' : '草稿已保存'
  })
}
function sameSubtitle(item, subtitle) {
  return item.file === subtitle.file && item.original === subtitle.original
}
function canAssign(track, subtitle) {
  return track.subtitles.length < 24 && !track.subtitles.some((item) => item.file === subtitle.file)
}
function assign(group, subtitle, track) {
  if (!track || !canAssign(track, subtitle)) return
  track.subtitles.push({ ...subtitle })
  group.pending = group.pending.filter((item) => !sameSubtitle(item, subtitle))
}
function reuseSubtitle(subtitle, trackId) {
  const folder = work.value.folders.find((item) => item.tracks.some((track) => track.id === trackId))
  if (folder) assign(folder, subtitle, folder.tracks.find((track) => track.id === trackId))
  reuseSource.value = null
}
function normalizedName(name) {
  return name.normalize().toLowerCase()
}
function matchingTracks(tracks, subtitle) {
  const name = stem(normalizedName(subtitle.original))
  const base = audioFormats.includes(extension(name)) ? stem(name) : name
  if (base !== name) {
    const exact = tracks.filter((track) => normalizedName(track.original) === name)
    if (exact.length) return exact
  }
  return tracks.filter((track) => {
    const trackName = stem(normalizedName(track.original))
    return trackName === name || trackName === base
  })
}
function autoPair(group) {
  for (const subtitle of [...group.pending]) {
    const matching = matchingTracks(group.tracks, subtitle)
    if (matching.length === 1) assign(group, subtitle, matching[0])
  }
}
function keepUnassigned(group, subtitle) {
  const stillAssigned = work.value.folders.some((folder) => folder.tracks.some((track) =>
    track.subtitles.some((item) => sameSubtitle(item, subtitle))))
  if (!stillAssigned && !group.pending.some((item) => sameSubtitle(item, subtitle))) {
    group.pending.push(subtitle)
  }
}
function detach(group, track, index) {
  const [subtitle] = track.subtitles.splice(index, 1)
  keepUnassigned(group, subtitle)
  reuseSource.value = null
}
function removeTrack(group, index) {
  const [track] = group.tracks.splice(index, 1)
  for (const subtitle of track.subtitles) keepUnassigned(group, subtitle)
  reuseSource.value = null
}
function enqueue(event, kind, group) {
  const files = [...event.target.files]
  event.target.value = ''
  if (!files.length) return
  return run(async () => {
    const previous = jobs.value.length
    jobs.value.push(...files.map((file) => ({
      id: novelId(), file, name: file.name, kind, folder: group?.id, progress: 0, state: 'queued', error: '',
    })))
    for (const job of jobs.value.slice(previous)) await upload(job)
    if (group) autoPair(group)
  })
}
async function upload(job) {
  job.state = 'uploading'
  job.progress = 0
  job.error = ''
  try {
    const image = job.kind !== 'directory'
    const type = image ? 'jpg' : extension(job.file.name)
    if (!image && !uploadFormats.includes(type)) throw new Error('请选择 MP3、WAV、FLAC、LRC 或 VTT')
    const payload = image ? await prepareNovelImage(job.file) : job.file
    const { id, revision } = work.value
    const storage = revision === null ? storageChoice.value : undefined
    if (storage) storageLocked.value = true
    const file = await uploadAudio(props.library, id, type, payload, (progress) => { job.progress = progress }, revision, storage)
    const original = job.file.name.slice(0, 160)
    const name = stem(job.file.name).trim().slice(0, 160) || original
    if (job.kind === 'cover') {
      work.value.cover = file
    } else if (job.kind === 'gallery') {
      if (!work.value.gallery.some((item) => item.file === file)) work.value.gallery.push({ file, alt: '' })
    } else {
      const group = work.value.folders.find((item) => item.id === job.folder)
      if (audioFormats.includes(type)) {
        if (!group.tracks.some((item) => item.file === file && item.original === original)) {
          group.tracks.push({ id: novelId(), title: name, original, file, subtitles: [] })
        }
      } else if (![...group.pending, ...group.tracks.flatMap((item) => item.subtitles)]
        .some((item) => item.file === file && item.original === original)) {
        group.pending.push({ name, original, file })
      }
    }
    job.state = 'done'
    // The work now references the uploaded file, so the browser can release the original File.
    job.file = null
  } catch (e) {
    job.state = 'failed'
    job.error = typeof e.message === 'string' ? e.message : '上传失败'
    if ([401, 403].includes(e.status)) emit('denied')
  }
}
function retry(job) {
  return run(async () => {
    await upload(job)
    const group = work.value.folders.find((item) => item.id === job.folder)
    if (group) autoPair(group)
  })
}
onMounted(() => {
  run(list)
  window.addEventListener('beforeunload', beforeUnload)
})
onBeforeUnmount(() => window.removeEventListener('beforeunload', beforeUnload))
</script>

<template>
  <section class="paper asmr-manager" :aria-busy="busy">
    <p v-if="error" class="feedback invalid" role="alert">{{ error }}</p>
    <p v-if="notice" class="feedback" role="status">{{ notice }}</p>
    <template v-if="!work">
      <div class="list-head"><h2>{{ labels.collection }}</h2><ElButton type="primary" :disabled="busy" @click="create">新建{{ labels.unit }}</ElButton></div>
      <div v-for="item in works" :key="item.id" class="visibility-row">
        <button type="button" class="article-row" :disabled="busy" @click="openWork(item)">
          <span class="row-icon"><component :is="music ? Disc3 : Headphones" :size="20" /></span>
          <span class="row-info">
            <strong>{{ item.title }}</strong>
            <small v-if="item.rj_code">DLSITE 号：{{ item.rj_code }}</small>
            <small v-if="!music">声优：{{ item.voice_actors?.join('，') || '—' }}</small>
          </span>
          <span v-if="item.deleting" class="badge">待完成删除</span>
          <VisibilitySwitch v-else :state="item.state" :visible="item.visible" />
          <ChevronRight :size="15" />
        </button>
      </div>
      <p v-if="works && !works.length" class="state">还没有{{ labels.name }}。</p>
      <ElButton v-if="!works && !busy" @click="run(list)">重新加载</ElButton>
    </template>
    <template v-else>
      <button type="button" class="back-link" :disabled="busy" @click="allowLeave() && run(list)">← 返回{{ labels.collection }}</button>
      <div class="list-head">
        <h2>{{ work.deleting ? work.title : (work.revision === null ? '新建' : '编辑') + (music ? '' : ' ') + labels.name }}</h2>
        <div class="asmr-actions">
          <span v-if="work.deleting" class="badge">待完成删除</span>
          <VisibilitySwitch v-else :state="work.state" :visible="work.visible"
            :editable="canPublish && work.revision !== null" :disabled="busy" @change="changeVisibility" />
          <ElButton v-if="canDelete(work)" type="danger" plain size="small" :disabled="busy || movingStorage" @click="removeWork(work)">
            {{ work.deleting ? '重试删除' : '删除' + labels.unit }}
          </ElButton>
        </div>
      </div>
      <div v-if="!work.deleting" class="asmr-storage">
        <label v-if="work.revision === null">文件存储位置
          <select v-model="storageChoice" :disabled="busy || storageLocked">
            <option value="rustfs">RustFS</option>
            <option value="r2" :disabled="!r2Available">R2</option>
          </select>
        </label>
        <div v-else class="asmr-actions">
          <span>文件存储位置 {{ storageNames[storageState.storage] }}</span>
          <ElButton v-if="r2Available" size="small" :disabled="busy || movingStorage" @click="migrateStorage">
            {{ storageState.migration?.state === 'failed' ? '重试迁移到 ' : '迁移到 ' }}{{ storageNames[storageTarget] }}
          </ElButton>
        </div>
        <small v-if="!r2Available">R2 尚未配置</small>
        <small v-if="work.revision === null && storageLocked">保存草稿后可迁移整个{{ labels.unit }}。</small>
        <p v-if="movingStorage" role="status">
          正在{{ storageState.migration.state === 'queued' ? '等待' : '' }}迁移到 {{ storageNames[storageState.migration.target] }}
          <span v-if="storageState.migration.total">（{{ storageState.migration.copied }} / {{ storageState.migration.total }} 个文件）</span>
        </p>
        <p v-else-if="storageState.migration?.state === 'failed'" class="upload-error" role="status">迁移失败，文件仍从原位置读取。</p>
      </div>
      <form v-if="!work.deleting" @submit.prevent="save('draft')">
        <fieldset :disabled="busy || movingStorage">
          <label>{{ labels.unit }}名称 <input v-model="work.title" maxlength="160" required /></label>
          <label v-if="music">艺术家 <input v-model="work.artist" maxlength="160" /></label>
          <label v-else>声优 <input v-model="work.voice_actors" placeholder="多位声优用逗号分隔" /></label>
          <label v-if="!music">DLSITE 号 <input v-model="work.rj_code" maxlength="32" placeholder="例如 RJ01234567 或 VJ01002074" spellcheck="false" /></label>
          <label>简介 <textarea v-model="work.summary" rows="3" maxlength="3000"></textarea></label>
          <label>{{ labels.unit }}标签 <input v-model="work.tags" placeholder="多个标签用逗号分隔" /></label>
          <div class="asmr-media-edit">
            <label>封面 <input type="file" accept="image/*" @change="enqueue($event, 'cover')" /></label>
            <div v-if="work.cover" class="media-preview">
              <img :src="fileUrl(library, work.id, work.cover, true)" alt="封面预览" />
              <ElButton @click="work.cover = null">移除封面</ElButton>
            </div>
            <label>{{ music ? labels.gallery : '画廊图片' }} <input type="file" accept="image/*" multiple @change="enqueue($event, 'gallery')" /></label>
            <div v-for="(image, i) in work.gallery" :key="image.file" class="media-preview">
              <img :src="fileUrl(library, work.id, image.file, true)" alt="" />
              <input v-model="image.alt" :aria-label="'图片 ' + (i + 1) + ' 的说明'" placeholder="图片说明（可选）" maxlength="200" />
              <div class="asmr-actions">
                <ElButton :disabled="i === 0" aria-label="上移图片" @click="move(work.gallery, i, -1)">↑</ElButton>
                <ElButton :disabled="i === work.gallery.length - 1" aria-label="下移图片" @click="move(work.gallery, i, 1)">↓</ElButton>
                <ElButton @click="work.gallery.splice(i, 1)">移除图片</ElButton>
              </div>
            </div>
          </div>
          <div class="list-head asmr-directory-head"><h2>{{ labels.track }}目录</h2><ElButton @click="addFolder">添加{{ labels.folder }}</ElButton></div>
          <section v-for="(group, f) in work.folders" :key="group.id" class="asmr-folder-edit">
            <div class="asmr-actions">
              <label class="grow">{{ labels.folder }}名称 <input v-model="group.title" maxlength="160" :placeholder="music ? '例如 Disc 2' : '例如 后日谈'" required /></label>
              <ElButton :disabled="f === 0" :aria-label="'上移' + labels.folder" @click="move(work.folders, f, -1)">↑</ElButton>
              <ElButton :disabled="f === work.folders.length - 1" :aria-label="'下移' + labels.folder" @click="move(work.folders, f, 1)">↓</ElButton>
              <ElButton @click="removeFolder(f)">移除{{ labels.folder }}</ElButton>
            </div>
            <label>上传音频和{{ labels.lyrics }} <input type="file" :accept="acceptedFiles" multiple @change="enqueue($event, 'directory', group)" /></label>
            <small>支持 MP3、WAV、FLAC 音频和 UTF-8 编码的 LRC、VTT。同一{{ labels.folder }}内会自动匹配同名文件，也支持 1.wav.vtt 这样的命名。</small>
            <div v-for="(track, t) in group.tracks" :key="track.id" class="asmr-track-edit">
              <label>{{ labels.track }}名称 <input v-model="track.title" maxlength="160" required /></label>
              <small>{{ track.original }}</small>
              <div class="asmr-actions">
                <ElButton :disabled="t === 0" :aria-label="'上移' + labels.track" @click="move(group.tracks, t, -1)">↑</ElButton>
                <ElButton :disabled="t === group.tracks.length - 1" :aria-label="'下移' + labels.track" @click="move(group.tracks, t, 1)">↓</ElButton>
                <label v-if="work.folders.length > 1">移动到
                  <select :value="group.id" @change="moveTrack(group, t, $event.target.value)">
                    <option v-for="target in work.folders" :key="target.id" :value="target.id">{{ target.title }}</option>
                  </select>
                </label>
                <ElButton @click="removeTrack(group, t)">移除{{ labels.track }}</ElButton>
              </div>
              <div v-for="(sub, s) in track.subtitles" :key="sub.file" class="asmr-sub-edit">
                <label>{{ labels.lyrics }}名称 <input v-model="sub.name" maxlength="160" required /></label>
                <small>{{ sub.original }}</small>
                <ElButton :aria-expanded="reuseSource === sub" @click="reuseSource = reuseSource === sub ? null : sub">
                  {{ reuseSource === sub ? '取消复用' : '复用到其他' + labels.track }}
                </ElButton>
                <ElButton @click="detach(group, track, s)">解除配对</ElButton>
                <select v-if="reuseSource === sub" :aria-label="'选择复用目标' + labels.track" value=""
                  @change="reuseSubtitle(sub, $event.target.value)">
                  <option value="" disabled>{{ reuseTargets.length ? '选择' + labels.track : '没有可用的' + labels.track }}</option>
                  <optgroup v-for="{ folder, tracks } in reuseTargets" :key="folder.id" :label="folder.title">
                    <option v-for="target in tracks" :key="target.id" :value="target.id">
                      {{ target.title }}（{{ target.original }}）
                    </option>
                  </optgroup>
                </select>
              </div>
            </div>
            <div v-if="group.pending.length" class="asmr-pending">
              <strong>待配对{{ labels.lyrics }}</strong>
              <div v-for="(sub, i) in group.pending" :key="i" class="asmr-actions">
                <span class="grow">{{ sub.original }}</span>
                <select :aria-label="'选择目标' + labels.track" value="" @change="assign(group, sub, group.tracks.find(track => track.id === $event.target.value))">
                  <option value="" disabled>选择{{ labels.track }}</option>
                  <option v-for="track in group.tracks" :key="track.id" :value="track.id"
                    :disabled="!canAssign(track, sub)">{{ track.title }}（{{ track.original }}）</option>
                </select>
                <ElButton @click="group.pending.splice(i, 1)">移除{{ labels.lyrics }}</ElButton>
              </div>
            </div>
          </section>
          <div class="edit-actions">
            <ElButton native-type="submit">保存草稿</ElButton>
            <ElButton v-if="canPublish" type="primary" @click="save('publish')">
              {{ work.state === 'draft' ? '发布' + labels.unit : '发布更新' }}
            </ElButton>
          </div>
        </fieldset>
      </form>
      <section v-if="jobs.length" class="asmr-uploads" aria-label="上传记录">
        <h3>上传记录</h3>
        <div v-for="job in jobs" :key="job.id" class="asmr-actions">
          <span class="grow">{{ job.name }}</span>
          <span v-if="job.state === 'done'">已上传</span>
          <span v-else-if="job.state === 'queued'">等待上传</span>
          <template v-else-if="job.state === 'uploading'">
            <progress :value="job.progress" max="100" :aria-label="job.name" /><span>{{ job.progress }}%</span>
          </template>
          <template v-else>
            <span class="upload-error">{{ job.error }}</span>
            <ElButton :disabled="busy || movingStorage" @click="retry(job)">重试</ElButton>
            <ElButton :disabled="busy" @click="jobs = jobs.filter(item => item.id !== job.id)">清除记录</ElButton>
          </template>
        </div>
      </section>
    </template>
  </section>
</template>

<style scoped>
.asmr-manager fieldset {
  display: grid;
  gap: 14px;
  margin: 0;
  padding: 0;
  border: 0;
  min-width: 0;
}
.asmr-manager select {
  max-width: 100%;
  font: inherit;
  padding: 5px;
  border: 1px solid var(--line);
  border-radius: 5px;
  color: var(--accent);
  background: var(--panel);
}
.asmr-manager small { color: var(--muted); overflow-wrap: anywhere; }
.asmr-storage { display: grid; justify-items: start; gap: 6px; margin-bottom: 14px; }
.asmr-storage p { margin: 0; }
.asmr-media-edit, .asmr-folder-edit, .asmr-track-edit, .asmr-pending, .asmr-uploads {
  display: grid;
  min-width: 0;
  gap: 9px;
  border: 1px solid var(--line);
  border-radius: 9px;
  padding: 12px;
}
.asmr-media-edit, .asmr-folder-edit, .asmr-uploads { background: var(--wash); }
.asmr-track-edit, .asmr-pending { background: var(--panel); }
.asmr-directory-head { margin: 10px 0 0; }
.asmr-actions, .media-preview, .asmr-sub-edit { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.asmr-actions .grow { flex: 1 1 160px; overflow-wrap: anywhere; }
.asmr-actions label { flex: 0 1 auto; }
.media-preview img { max-width: 125px; max-height: 100px; border-radius: 4px; }
.media-preview input, .asmr-sub-edit label { flex: 1 1 150px; }
.asmr-sub-edit { border-top: 1px solid var(--line); padding-top: 8px; }
.asmr-manager .el-button + .el-button { margin-left: 0; }
.asmr-uploads { margin-top: 16px; }
.asmr-uploads h3 { margin: 0; font-size: 16px; }
.upload-error { color: var(--danger); }
</style>
