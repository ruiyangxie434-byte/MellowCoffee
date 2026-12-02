<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref } from "vue";
import {
  BarChart3,
  Boxes,
  ClipboardList,
  Coffee,
  PackagePlus,
  Pencil,
  Plus,
  RefreshCw,
  Users,
  X,
} from "lucide-vue-next";
import {
  api,
  currency,
  dateLabel,
  errorText,
  statuses,
  type Category,
  type Dashboard,
  type Ingredient,
  type InventoryLog,
  type Order,
  type Person,
  type Product,
  type StaffSummary,
} from "./api";

const SalesChart = defineAsyncComponent(() => import("./SalesChart.vue"));
const emit = defineEmits<{ notify: [message: string] }>();
const tabs = [
  { id: "overview", label: "经营概览", icon: BarChart3 },
  { id: "products", label: "菜单与配方", icon: Coffee },
  { id: "stock", label: "原料库存", icon: Boxes },
  { id: "people", label: "顾客与员工", icon: Users },
  { id: "orders", label: "订单与评价", icon: ClipboardList },
] as const;
const tab = ref<(typeof tabs)[number]["id"]>("overview");
const dashboard = ref<Dashboard>();
const ingredients = ref<Ingredient[]>([]);
const inventoryLogs = ref<InventoryLog[]>([]);
const categories = ref<Category[]>([]);
const products = ref<Product[]>([]);
const people = ref<Person[]>([]);
const orders = ref<Order[]>([]);
const personType = ref<"customers" | "employees">("customers");
const loading = ref(false);
const error = ref("");
const editError = ref("");
const editBusy = ref(false);
type Editor = "product" | "ingredient" | "restock" | "person";
interface Draft {
  name?: string;
  category_id?: string | number;
  description?: string;
  price?: string | number;
  image_path?: string;
  active?: boolean;
  unit?: string;
  stock?: string | number;
  low_threshold?: string | number;
  quantity?: string | number;
  phone?: string;
  employee_no?: string;
  gender?: string;
  position?: string;
}
const editor = ref<Editor | null>(null);
const editingId = ref<number>();
const draft = ref<Draft>({});
const recipe = ref<{ ingredient_id: number; quantity: string | number }[]>([]);
const staff = ref<StaffSummary[]>();
const start = ref(dateInput(-6));
const end = ref(dateInput(0));
const staffError = ref("");
const staffBusy = ref(false);

function dateInput(offset: number) {
  const local = new Date();
  local.setDate(local.getDate() + offset);
  return [
    local.getFullYear(),
    String(local.getMonth() + 1).padStart(2, "0"),
    String(local.getDate()).padStart(2, "0"),
  ].join("-");
}

const metrics = computed(() => {
  const kpis = dashboard.value?.kpis;
  return [
    {
      label: "今日已完成订单金额",
      value: currency(kpis?.today_revenue ?? 0),
      icon: BarChart3,
    },
    {
      label: "今日新订单",
      value: kpis?.today_orders ?? 0,
      icon: ClipboardList,
    },
    { label: "进行中订单", value: kpis?.active_orders ?? 0, icon: Coffee },
    { label: "低库存原料", value: kpis?.low_stock_count ?? 0, icon: Boxes },
  ];
});
const lowStock = computed(() =>
  (dashboard.value?.inventory || []).filter(
    (item) => Number(item.stock) <= Number(item.low_threshold),
  ),
);
async function load() {
  loading.value = true;
  error.value = "";
  try {
    if (tab.value === "overview") {
      dashboard.value = await api<Dashboard>("/admin/dashboard");
      if (staff.value) await loadStaff();
    } else if (tab.value === "products") {
      const [menu, stock] = await Promise.all([
        api<{ products: Product[]; categories: Category[] }>("/admin/products"),
        api<{ ingredients: Ingredient[] }>("/admin/ingredients"),
      ]);
      products.value = menu.products;
      categories.value = menu.categories;
      ingredients.value = stock.ingredients;
    } else if (tab.value === "stock") {
      const [stock, movements] = await Promise.all([
        api<{ ingredients: Ingredient[] }>("/admin/ingredients"),
        api<{ logs: InventoryLog[] }>("/admin/inventory-logs"),
      ]);
      ingredients.value = stock.ingredients;
      inventoryLogs.value = movements.logs;
    } else if (tab.value === "people") {
      const kind = personType.value;
      const records = await api<Record<typeof kind, Person[]>>(
        "/admin/" + kind,
      );
      if (personType.value === kind) people.value = records[kind];
    } else {
      orders.value = (await api<{ orders: Order[] }>("/orders")).orders;
    }
  } catch (cause) {
    error.value = errorText(cause);
  } finally {
    loading.value = false;
  }
}
function setTab(next: typeof tab.value) {
  tab.value = next;
  void load();
}
function setPeople(next: typeof personType.value) {
  personType.value = next;
  people.value = [];
  void load();
}
async function loadStaff() {
  staffBusy.value = true;
  staffError.value = "";
  try {
    const query = new URLSearchParams({ start: start.value, end: end.value });
    staff.value = (
      await api<{ staff: StaffSummary[] }>("/admin/staff-stats?" + query)
    ).staff;
  } catch (cause) {
    staffError.value = errorText(cause);
  } finally {
    staffBusy.value = false;
  }
}
function begin(kind: Editor, record?: Product | Ingredient | Person) {
  editingId.value = record?.id;
  editor.value = kind;
  editError.value = "";
  if (kind === "product") {
    const existing = record as Product | undefined;
    draft.value = {
      name: existing?.name || "",
      category_id: existing?.category_id || categories.value[0]?.id || "",
      description: existing?.description || "",
      price: existing?.price || "",
      image_path: existing?.image_path || "",
      active: existing ? Boolean(existing.active) : true,
    };
    recipe.value = existing?.recipe?.map((item) => ({ ...item })) || [];
  } else if (kind === "ingredient" || kind === "restock") {
    const existing = record as Ingredient | undefined;
    draft.value = {
      name: existing?.name || "",
      unit: existing?.unit || "",
      stock: existing?.stock || 0,
      low_threshold: existing?.low_threshold || 0,
      quantity: "",
    };
  } else {
    const existing = record as Person;
    draft.value = {
      name: existing.name,
      phone: existing.phone || "",
      active: Boolean(existing.active),
    };
    if (personType.value === "employees")
      Object.assign(draft.value, {
        employee_no: existing.employee_no || "",
        gender: existing.gender || "",
        position: existing.position || "",
      });
  }
}
function cancel() {
  if (!editBusy.value) editor.value = null;
}
async function save() {
  editBusy.value = true;
  editError.value = "";
  const id = editingId.value;
  try {
    if (editor.value === "product") {
      await api(
        "/admin/products" + (id ? "/" + id : ""),
        id ? "PATCH" : "POST",
        {
          ...draft.value,
          category_id: Number(draft.value.category_id),
          recipe: recipe.value,
        },
      );
    } else if (editor.value === "ingredient") {
      const { name, unit, stock, low_threshold } = draft.value;
      await api(
        "/admin/ingredients" + (id ? "/" + id : ""),
        id ? "PATCH" : "POST",
        id
          ? { name, unit, low_threshold }
          : { name, unit, stock, low_threshold },
      );
    } else if (editor.value === "restock") {
      await api("/admin/ingredients/" + id + "/restock", "POST", {
        quantity: draft.value.quantity,
      });
    } else {
      await api("/admin/" + personType.value + "/" + id, "PATCH", draft.value);
    }
    editor.value = null;
    emit("notify", "已保存");
    await load();
  } catch (cause) {
    editError.value = errorText(cause);
  } finally {
    editBusy.value = false;
  }
}
onMounted(load);
</script>

<template>
  <div class="view-header">
    <div>
      <span class="eyebrow">STORE CONSOLE</span>
      <h1>门店管理</h1>
      <p>查看门店经营、菜单配方和原料库存。</p>
    </div>
    <button class="button secondary" :disabled="loading" @click="load">
      <RefreshCw :size="16" /> 刷新数据
    </button>
  </div>
  <nav class="admin-tabs" aria-label="后台模块">
    <button
      v-for="item in tabs"
      :key="item.id"
      :class="{ selected: tab === item.id }"
      :aria-pressed="tab === item.id"
      @click="setTab(item.id)"
    >
      <component :is="item.icon" :size="17" /> {{ item.label }}
    </button>
  </nav>
  <p v-if="error" class="alert" role="alert">{{ error }}</p>
  <div v-else-if="loading" class="empty-block">正在读取数据…</div>

  <template v-else-if="tab === 'overview' && dashboard">
    <div class="metrics">
      <div v-for="metric in metrics" :key="metric.label" class="panel metric">
        <span class="metric-icon"
          ><component :is="metric.icon" :size="20" /></span
        ><span>{{ metric.label }}</span
        ><strong>{{ metric.value }}</strong>
      </div>
    </div>
    <div class="analysis-grid">
      <section class="panel padded">
        <div class="table-head">
          <div>
            <h2>近 7 天订单金额</h2>
            <p>按取餐完成日期汇总</p>
          </div>
        </div>
        <SalesChart :points="dashboard.trend" />
      </section>
      <section class="panel padded">
        <div class="table-head">
          <div>
            <h2>热销商品</h2>
            <p>近 7 天已完成订单</p>
          </div>
        </div>
        <div v-if="!dashboard.bestsellers.length" class="board-empty">
          暂无销售数据
        </div>
        <div
          v-for="(item, index) in dashboard.bestsellers"
          :key="item.product_name"
          class="rank-row"
        >
          <span>{{ index + 1 }}</span
          ><strong>{{ item.product_name }}</strong
          ><span>{{ item.quantity }} 份</span>
        </div>
      </section>
    </div>
    <section class="panel padded">
      <div class="table-head">
        <div>
          <h2>员工制作统计</h2>
          <p>以制作完成日期计算，包含零单员工。</p>
        </div>
      </div>
      <form class="date-filter" @submit.prevent="loadStaff">
        <label>开始日期<input v-model="start" type="date" required /></label>
        <label>结束日期<input v-model="end" type="date" required /></label>
        <button class="button primary" :disabled="staffBusy">
          {{ staffBusy ? "查询中…" : "查询" }}
        </button>
      </form>
      <p v-if="staffError" class="alert" role="alert">{{ staffError }}</p>
      <div class="scroll-table">
        <table>
          <thead>
            <tr>
              <th>工号</th>
              <th>姓名</th>
              <th>制作订单数</th>
              <th>平均制作时间</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in staff ?? dashboard.staff"
              :key="item.employee_no"
            >
              <td>{{ item.employee_no }}</td>
              <td>{{ item.name }}</td>
              <td>{{ item.order_count }}</td>
              <td>
                {{
                  item.avg_minutes === null
                    ? "—"
                    : Number(item.avg_minutes).toFixed(1) + " 分钟"
                }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <section class="panel padded">
      <div class="table-head">
        <div>
          <h2>低库存预警</h2>
          <p>库存达到或低于预警阈值的原料。</p>
        </div>
      </div>
      <div v-if="!lowStock.length" class="board-empty">暂无低库存原料</div>
      <div v-for="item in lowStock" :key="item.id" class="completed-line">
        <strong>{{ item.name }}</strong
        ><span>{{ Number(item.stock) }} {{ item.unit }}</span
        ><span>阈值 {{ Number(item.low_threshold) }} {{ item.unit }}</span>
      </div>
    </section>
  </template>

  <section v-else-if="tab === 'products'" class="panel padded">
    <div class="table-head">
      <div>
        <h2>菜单与配方</h2>
        <p>商品价格、上下架状态及每份所用原料。</p>
      </div>
      <button class="button primary" @click="begin('product')">
        <Plus :size="17" /> 新增商品
      </button>
    </div>
    <div v-if="!products.length" class="board-empty">还没有商品</div>
    <div v-else class="scroll-table">
      <table>
        <thead>
          <tr>
            <th>商品</th>
            <th>分类</th>
            <th>单价</th>
            <th>配方原料数</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in products" :key="item.id">
            <td>
              <strong>{{ item.name }}</strong>
            </td>
            <td>{{ item.category }}</td>
            <td>{{ currency(item.price) }}</td>
            <td>{{ item.recipe?.length || 0 }}</td>
            <td>
              <span
                class="status"
                :class="
                  item.active
                    ? item.available
                      ? 'completed'
                      : 'pending'
                    : 'neutral'
                "
                >{{
                  item.active ? (item.available ? "可点单" : "售罄") : "已下架"
                }}</span
              >
            </td>
            <td>
              <button
                class="text-button row-action"
                @click="begin('product', item)"
              >
                <Pencil :size="15" /> 编辑
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <section v-else-if="tab === 'stock'" class="panel padded">
    <div class="table-head">
      <div>
        <h2>原料库存</h2>
        <p>库存以原料计量，补货记录进入库存流水。</p>
      </div>
      <button class="button primary" @click="begin('ingredient')">
        <Plus :size="17" /> 新增原料
      </button>
    </div>
    <div v-if="!ingredients.length" class="board-empty">还没有原料</div>
    <div v-else class="scroll-table">
      <table>
        <thead>
          <tr>
            <th>原料</th>
            <th>在库</th>
            <th>预警阈值</th>
            <th>状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in ingredients" :key="item.id">
            <td>
              <strong>{{ item.name }}</strong>
            </td>
            <td>{{ Number(item.stock) }} {{ item.unit }}</td>
            <td>{{ Number(item.low_threshold) }} {{ item.unit }}</td>
            <td>
              <span
                class="status"
                :class="
                  Number(item.stock) <= Number(item.low_threshold)
                    ? 'pending'
                    : 'completed'
                "
                >{{
                  Number(item.stock) <= Number(item.low_threshold)
                    ? "需补货"
                    : "正常"
                }}</span
              >
            </td>
            <td class="inline-actions">
              <button
                class="text-button row-action"
                @click="begin('restock', item)"
              >
                <PackagePlus :size="15" /> 补货</button
              ><button
                class="text-button row-action"
                @click="begin('ingredient', item)"
              >
                <Pencil :size="15" /> 编辑
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <section v-if="tab === 'stock' && !loading && !error" class="panel padded">
    <div class="table-head">
      <div>
        <h2>库存流水</h2>
        <p>最近 60 条扣减和补货记录。</p>
      </div>
    </div>
    <div v-if="!inventoryLogs.length" class="board-empty">暂无库存流水</div>
    <div v-else class="scroll-table">
      <table>
        <thead>
          <tr>
            <th>时间</th>
            <th>原料</th>
            <th>类型</th>
            <th>变化</th>
            <th>原库存</th>
            <th>现库存</th>
            <th>关联订单</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="entry in inventoryLogs" :key="entry.id">
            <td>{{ dateLabel(entry.created_at) }}</td>
            <td>{{ entry.ingredient_name }}</td>
            <td>
              {{ entry.movement_type === "restock" ? "补货" : "订单扣减" }}
            </td>
            <td>
              {{ Number(entry.quantity) > 0 ? "+" : ""
              }}{{ Number(entry.quantity) }} {{ entry.unit }}
            </td>
            <td>{{ Number(entry.before_stock) }} {{ entry.unit }}</td>
            <td>{{ Number(entry.after_stock) }} {{ entry.unit }}</td>
            <td>{{ entry.order_no || "—" }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <section
    v-else-if="tab === 'people' && !loading && !error"
    class="panel padded"
  >
    <div class="table-head">
      <h2>顾客与员工</h2>
      <div class="category-list">
        <button
          :class="{ selected: personType === 'customers' }"
          @click="setPeople('customers')"
        >
          顾客</button
        ><button
          :class="{ selected: personType === 'employees' }"
          @click="setPeople('employees')"
        >
          员工
        </button>
      </div>
    </div>
    <div v-if="!people.length" class="board-empty">暂无记录</div>
    <div v-else class="scroll-table">
      <table>
        <thead>
          <tr>
            <th v-if="personType === 'employees'">工号</th>
            <th>姓名</th>
            <th v-if="personType === 'employees'">性别</th>
            <th>联系方式</th>
            <th v-if="personType === 'employees'">职位</th>
            <th>账号状态</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in people" :key="item.id">
            <td v-if="personType === 'employees'">{{ item.employee_no }}</td>
            <td>
              <strong>{{ item.name }}</strong>
            </td>
            <td v-if="personType === 'employees'">{{ item.gender || "—" }}</td>
            <td>{{ item.phone || "—" }}</td>
            <td v-if="personType === 'employees'">{{ item.position }}</td>
            <td>{{ item.active ? "已启用" : "已停用" }}</td>
            <td>
              <button
                class="text-button row-action"
                @click="begin('person', item)"
              >
                <Pencil :size="15" /> 编辑
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <section
    v-else-if="tab === 'orders' && !loading && !error"
    class="panel padded"
  >
    <div class="table-head">
      <div>
        <h2>订单与评价</h2>
        <p>按下单时间查看近期业务记录。</p>
      </div>
    </div>
    <div v-if="!orders.length" class="board-empty">暂无订单</div>
    <div v-else class="scroll-table">
      <table>
        <thead>
          <tr>
            <th>订单号</th>
            <th>顾客</th>
            <th>下单时间</th>
            <th>状态</th>
            <th>金额</th>
            <th>评价</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in orders" :key="item.id">
            <td>{{ item.order_no }}</td>
            <td>{{ item.customer_name }}</td>
            <td>{{ dateLabel(item.created_at) }}</td>
            <td>
              <span class="status" :class="item.status">{{
                statuses[item.status]
              }}</span>
            </td>
            <td>{{ currency(item.total_amount) }}</td>
            <td>
              {{
                item.review
                  ? item.review.rating + " 星 " + (item.review.comment || "")
                  : "—"
              }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <div v-if="editor" class="modal-backdrop" @click.self="cancel">
    <section
      class="modal editor"
      role="dialog"
      aria-modal="true"
      aria-label="编辑记录"
    >
      <button class="icon-button modal-close" aria-label="关闭" @click="cancel">
        <X :size="20" />
      </button>
      <h2>
        {{
          {
            product: editingId ? "编辑商品" : "新增商品",
            ingredient: editingId ? "编辑原料" : "新增原料",
            restock: "登记补货",
            person: "维护档案",
          }[editor]
        }}
      </h2>
      <form @submit.prevent="save">
        <template v-if="editor === 'product'">
          <label
            >名称<input v-model="draft.name" required maxlength="80"
          /></label>
          <div class="form-grid">
            <label
              >分类<select v-model.number="draft.category_id" required>
                <option
                  v-for="item in categories"
                  :key="item.id"
                  :value="item.id"
                >
                  {{ item.name }}
                </option>
              </select></label
            ><label
              >单价<input
                v-model="draft.price"
                type="number"
                min="0.01"
                step="0.01"
                required
            /></label>
          </div>
          <label
            >说明<textarea
              v-model="draft.description"
              rows="2"
              maxlength="255"
            ></textarea>
          </label>
          <label
            >本地图片路径<input
              v-model="draft.image_path"
              maxlength="255"
              placeholder="/images/coffee-latte.jpg"
          /></label>
          <label class="check"
            ><input v-model="draft.active" type="checkbox" /> 商品上架</label
          >
          <div class="recipe-head">
            <strong>每份配方</strong
            ><button
              v-if="ingredients.length"
              type="button"
              class="text-button"
              @click="
                recipe.push({ ingredient_id: ingredients[0].id, quantity: 1 })
              "
            >
              <Plus :size="15" /> 添加原料
            </button>
          </div>
          <div v-for="(line, index) in recipe" :key="index" class="recipe-line">
            <select
              v-model.number="line.ingredient_id"
              aria-label="配方原料"
              required
            >
              <option
                v-for="item in ingredients"
                :key="item.id"
                :value="item.id"
              >
                {{ item.name }}（{{ item.unit }}）
              </option></select
            ><input
              v-model="line.quantity"
              aria-label="每份用量"
              type="number"
              min="0.001"
              step="0.001"
              required
            /><button
              type="button"
              class="icon-button"
              aria-label="移除原料"
              @click="recipe.splice(index, 1)"
            >
              <X :size="18" />
            </button>
          </div>
        </template>
        <template v-else-if="editor === 'ingredient'">
          <label
            >原料名称<input v-model="draft.name" maxlength="80" required
          /></label>
          <div class="form-grid">
            <label
              >计量单位<input
                v-model="draft.unit"
                maxlength="12"
                required /></label
            ><label
              >预警阈值<input
                v-model="draft.low_threshold"
                type="number"
                step="0.001"
                min="0"
                required
            /></label>
          </div>
          <label v-if="!editingId"
            >期初库存<input
              v-model="draft.stock"
              type="number"
              min="0"
              step="0.001"
              required
          /></label>
        </template>
        <template v-else-if="editor === 'restock'"
          ><p>{{ draft.name }} · 当前 {{ draft.stock }} {{ draft.unit }}</p>
          <label
            >增加数量（{{ draft.unit }}）<input
              v-model="draft.quantity"
              type="number"
              min="0.001"
              step="0.001"
              required /></label
        ></template>
        <template v-else>
          <label
            >姓名<input v-model="draft.name" maxlength="80" required
          /></label>
          <label
            >联系方式<input v-model="draft.phone" type="tel" maxlength="24"
          /></label>
          <template v-if="personType === 'employees'"
            ><div class="form-grid">
              <label
                >工号<input
                  v-model="draft.employee_no"
                  maxlength="16"
                  required /></label
              ><label
                >性别<input v-model="draft.gender" maxlength="12"
              /></label>
            </div>
            <label
              >职位<input
                v-model="draft.position"
                maxlength="40"
                required /></label
          ></template>
          <label class="check"
            ><input v-model="draft.active" type="checkbox" /> 账号启用</label
          >
        </template>
        <p v-if="editError" class="alert" role="alert">{{ editError }}</p>
        <div class="form-actions">
          <button type="button" class="button secondary" @click="cancel">
            取消</button
          ><button class="button primary" :disabled="editBusy">
            {{ editBusy ? "保存中…" : "保存" }}
          </button>
        </div>
      </form>
    </section>
  </div>
</template>
