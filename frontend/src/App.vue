<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";
import {
  ChartNoAxesCombined,
  ChefHat,
  ChevronDown,
  ClipboardList,
  Coffee,
  LogIn,
  LogOut,
  Menu as MenuIcon,
  UserRound,
  X,
} from "lucide-vue-next";
import {
  api,
  errorText,
  pickupCode,
  type Category,
  type Order,
  type Product,
  type Profile,
  type Status,
  type User,
} from "./api";
import Menu from "./Menu.vue";
import Orders from "./Orders.vue";
import Kitchen from "./Kitchen.vue";
import Manage from "./Manage.vue";

type Page = "menu" | "orders" | "kitchen" | "manage";
const currentPage = (): Page => {
  const path = location.hash.replace(/^#\/?/, "");
  return path === "orders" || path === "kitchen" || path === "manage"
    ? path
    : "menu";
};
const page = ref(currentPage());
const user = ref<User | null>(null);
const checkingSession = ref(true);
const sessionError = ref("");
const products = ref<Product[]>([]);
const categories = ref<Category[]>([]);
const menuLoading = ref(true);
const menuError = ref("");
const orders = ref<Order[]>([]);
const ordersLoading = ref(false);
const ordersError = ref("");
const kitchenBusy = ref<number | null>(null);
const orderError = ref("");
const orderBusy = ref(false);
const message = ref("");
let messageTimer: number | undefined;
const cart = ref<Record<number, number>>({});
const dialog = ref<"login" | "profile" | null>(null);
const loginName = ref("");
const password = ref("");
const modalError = ref("");
const modalBusy = ref(false);
const profileName = ref("");
const profilePhone = ref("");
const accountOpen = ref(false);
const navOpen = ref(false);
const expectedRole = computed(
  () =>
    ({ orders: "customer", kitchen: "kitchen", manage: "admin", menu: null })[
      page.value
    ],
);
const demoAccounts = [
  { username: "customer", title: "顾客" },
  { username: "kitchen", title: "制作员工" },
  { username: "admin", title: "管理员" },
] as const;

function notify(text: string) {
  message.value = text;
  window.clearTimeout(messageTimer);
  messageTimer = window.setTimeout(() => {
    message.value = "";
  }, 3500);
}
function go(next: Page) {
  if (next === page.value) return;
  location.hash = "/" + next;
}
function closeModal() {
  if (modalBusy.value) return;
  dialog.value = null;
  modalError.value = "";
  password.value = "";
}
function showLogin() {
  accountOpen.value = false;
  loginName.value = expectedRole.value || "";
  modalError.value = "";
  dialog.value = "login";
}
function demoSelect(username: string) {
  loginName.value = username;
  password.value = "Mellow123!";
}
async function login() {
  modalBusy.value = true;
  modalError.value = "";
  try {
    const response = await api<{ user: User }>("/login", "POST", {
      username: loginName.value.trim(),
      password: password.value,
    });
    user.value = response.user;
    dialog.value = null;
    password.value = "";
    sessionError.value = "";
    notify("已登录 · " + response.user.name);
    const target = { customer: "menu", kitchen: "kitchen", admin: "manage" }[
      response.user.role
    ] as Page;
    if (
      (!expectedRole.value && target !== "menu") ||
      (expectedRole.value && expectedRole.value !== response.user.role)
    )
      go(target);
    else if (page.value === "orders" || page.value === "kitchen")
      await loadOrders();
  } catch (error) {
    modalError.value = errorText(error);
  } finally {
    modalBusy.value = false;
  }
}
async function logout() {
  try {
    await api("/logout", "POST");
    user.value = null;
    orders.value = [];
    accountOpen.value = false;
    go("menu");
    notify("已退出登录");
  } catch (error) {
    notify(errorText(error));
  }
}
async function showProfile() {
  accountOpen.value = false;
  modalError.value = "";
  dialog.value = "profile";
  modalBusy.value = true;
  try {
    const response = await api<{ profile: Profile }>("/profile");
    profileName.value = response.profile.name;
    profilePhone.value = response.profile.phone || "";
  } catch (error) {
    modalError.value = errorText(error);
  } finally {
    modalBusy.value = false;
  }
}
async function saveProfile() {
  modalBusy.value = true;
  modalError.value = "";
  try {
    const response = await api<{ profile: Profile }>("/profile", "PATCH", {
      name: profileName.value.trim(),
      phone: profilePhone.value.trim(),
    });
    if (user.value) user.value = { ...user.value, name: response.profile.name };
    dialog.value = null;
    notify("资料已保存");
  } catch (error) {
    modalError.value = errorText(error);
  } finally {
    modalBusy.value = false;
  }
}
async function loadMenu() {
  menuLoading.value = true;
  menuError.value = "";
  try {
    const result = await api<{ products: Product[]; categories: Category[] }>(
      "/menu",
    );
    products.value = result.products;
    categories.value = result.categories;
  } catch (error) {
    menuError.value = errorText(error);
  } finally {
    menuLoading.value = false;
  }
}
async function loadOrders() {
  if (ordersLoading.value) return;
  ordersLoading.value = true;
  ordersError.value = "";
  try {
    orders.value = (await api<{ orders: Order[] }>("/orders")).orders;
  } catch (error) {
    ordersError.value = errorText(error);
  } finally {
    ordersLoading.value = false;
  }
}
function changeCart(productId: number, delta: number) {
  const current = cart.value[productId] || 0;
  const product = products.value.find((item) => item.id === productId);
  if (delta > 0 && !product?.available) return;
  const quantity = Math.min(99, current + delta);
  if (quantity > 0) cart.value[productId] = quantity;
  else delete cart.value[productId];
  orderError.value = "";
}
async function checkout() {
  if (!user.value || user.value.role !== "customer") {
    showLogin();
    demoSelect("customer");
    return;
  }
  const items = Object.entries(cart.value)
    .filter(([id]) => products.value.some((item) => item.id === Number(id)))
    .map(([id, quantity]) => ({ product_id: Number(id), quantity }));
  if (!items.length) return;
  orderError.value = "";
  orderBusy.value = true;
  try {
    const result = await api<{ order: Order }>("/orders", "POST", { items });
    cart.value = {};
    notify("订单已提交 · 取餐号 " + pickupCode(result.order.id));
    go("orders");
    await loadMenu();
  } catch (error) {
    orderError.value = errorText(error);
  } finally {
    orderBusy.value = false;
  }
}
async function advance(id: number, status: Status) {
  kitchenBusy.value = id;
  ordersError.value = "";
  try {
    await api("/orders/" + id + "/status", "PATCH", { status });
    await loadOrders();
    notify("订单状态已更新");
  } catch (error) {
    ordersError.value = errorText(error);
  } finally {
    kitchenBusy.value = null;
  }
}
function detectPage() {
  const old = page.value;
  page.value = currentPage();
  accountOpen.value = false;
  navOpen.value = false;
  if (old !== page.value) window.scrollTo({ top: 0 });
  if (
    (page.value === "orders" || page.value === "kitchen") &&
    expectedRole.value === user.value?.role
  ) {
    orders.value = [];
    void loadOrders();
  }
  if (page.value === "menu" && old !== page.value) void loadMenu();
}
function keyboard(event: KeyboardEvent) {
  if (event.key === "Escape") {
    closeModal();
    accountOpen.value = false;
    navOpen.value = false;
  }
}
onMounted(async () => {
  window.addEventListener("hashchange", detectPage);
  window.addEventListener("keydown", keyboard);
  void loadMenu();
  try {
    user.value = (await api<{ user: User | null }>("/session")).user;
  } catch (error) {
    sessionError.value = errorText(error);
  } finally {
    checkingSession.value = false;
  }
  detectPage();
});
onUnmounted(() => {
  window.removeEventListener("hashchange", detectPage);
  window.removeEventListener("keydown", keyboard);
  window.clearTimeout(messageTimer);
});
</script>

<template>
  <header class="site-header">
    <div class="header-inner">
      <a class="brand" href="#/menu" aria-label="慢屿咖啡首页"
        ><span class="brand-mark"
          ><Coffee :size="22" :stroke-width="1.65" /></span
        ><span><strong>慢屿咖啡</strong><small>MELLOW COFFEE</small></span></a
      >
      <nav :class="{ 'nav-open': navOpen }" aria-label="主导航">
        <a href="#/menu" :class="{ current: page === 'menu' }"
          ><Coffee :size="16" /> 点单</a
        >
        <a href="#/orders" :class="{ current: page === 'orders' }"
          ><ClipboardList :size="16" /> 我的订单</a
        >
        <a href="#/kitchen" :class="{ current: page === 'kitchen' }"
          ><ChefHat :size="17" /> 制作看板</a
        >
        <a href="#/manage" :class="{ current: page === 'manage' }"
          ><ChartNoAxesCombined :size="17" /> 管理后台</a
        >
      </nav>
      <div class="header-account">
        <button
          v-if="!user"
          class="button secondary login-button"
          @click="showLogin"
        >
          <LogIn :size="17" /> 登录
        </button>
        <button
          v-else
          class="button secondary login-button"
          @click="accountOpen = !accountOpen"
          :aria-expanded="accountOpen"
        >
          <UserRound :size="16" /><span>{{ user.name }}</span
          ><ChevronDown :size="15" />
        </button>
        <div v-if="accountOpen && user" class="account-pop">
          <button v-if="user.role === 'customer'" @click="showProfile">
            <UserRound :size="16" /> 我的资料</button
          ><button @click="logout"><LogOut :size="16" /> 退出登录</button>
        </div>
      </div>
      <button
        class="icon-button nav-toggle"
        aria-label="展开导航"
        :aria-expanded="navOpen"
        @click="navOpen = !navOpen"
      >
        <MenuIcon :size="22" />
      </button>
    </div>
  </header>

  <main class="main-wrap">
    <Menu
      v-if="page === 'menu'"
      :products="products"
      :categories="categories"
      :cart="cart"
      :loading="menuLoading"
      :busy="orderBusy"
      :error="menuError"
      :order-error="orderError"
      @retry="loadMenu"
      @change="changeCart"
      @clear="cart = {}"
      @order="checkout"
    />
    <div v-else-if="checkingSession" class="empty-block">正在读取账户…</div>
    <div v-else-if="user?.role !== expectedRole" class="panel access-panel">
      <span class="brand-mark"><UserRound :size="24" /></span>
      <h1>
        {{
          {
            orders: "查看我的订单",
            kitchen: "进入制作看板",
            manage: "进入管理后台",
          }[page]
        }}
      </h1>
      <p v-if="sessionError" class="alert" role="alert">{{ sessionError }}</p>
      <p v-else>
        请使用{{
          { orders: "顾客", kitchen: "制作员工", manage: "管理员" }[page]
        }}账户登录。
      </p>
      <button class="button primary" @click="showLogin">
        <LogIn :size="17" /> {{ user ? "切换账户" : "登录" }}
      </button>
    </div>
    <Orders
      v-else-if="page === 'orders'"
      :orders="orders"
      :loading="ordersLoading"
      :error="ordersError"
      @refresh="loadOrders"
    />
    <Kitchen
      v-else-if="page === 'kitchen'"
      :orders="orders"
      :loading="ordersLoading"
      :error="ordersError"
      :busy="kitchenBusy"
      @refresh="loadOrders"
      @advance="advance"
    />
    <Manage v-else @notify="notify" />
  </main>
  <footer class="site-footer">
    <span>慢屿咖啡 · MELLOW COFFEE</span><span>课程演示系统</span>
  </footer>

  <div v-if="dialog" class="modal-backdrop" @click.self="closeModal">
    <section
      class="modal"
      role="dialog"
      aria-modal="true"
      :aria-label="dialog === 'login' ? '登录' : '我的资料'"
    >
      <button
        class="icon-button modal-close"
        aria-label="关闭"
        @click="closeModal"
      >
        <X :size="22" />
      </button>
      <template v-if="dialog === 'login'">
        <span class="brand-mark"><Coffee :size="24" /></span>
        <h2>登录慢屿咖啡</h2>
        <form @submit.prevent="login">
          <label
            >用户名<input v-model="loginName" autocomplete="username" required
          /></label>
          <label
            >密码<input
              v-model="password"
              type="password"
              autocomplete="current-password"
              required
          /></label>
          <p v-if="modalError" class="alert" role="alert">{{ modalError }}</p>
          <button class="button primary" :disabled="modalBusy">
            {{ modalBusy ? "正在登录…" : "登录" }}
          </button>
        </form>
        <div class="demo-accounts">
          <span>演示账户</span
          ><button
            v-for="account in demoAccounts"
            :key="account.username"
            class="button secondary"
            @click="demoSelect(account.username)"
          >
            {{ account.title }}
          </button>
        </div>
      </template>
      <template v-else>
        <h2>我的资料</h2>
        <form @submit.prevent="saveProfile">
          <label
            >姓名<input v-model="profileName" maxlength="60" required
          /></label>
          <label
            >联系方式<input v-model="profilePhone" type="tel" maxlength="30"
          /></label>
          <p v-if="modalError" class="alert" role="alert">{{ modalError }}</p>
          <button class="button primary" :disabled="modalBusy">保存资料</button>
        </form>
      </template>
    </section>
  </div>
  <div v-if="message" class="toast" role="status">{{ message }}</div>
</template>
