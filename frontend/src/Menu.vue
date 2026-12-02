<script setup lang="ts">
import { computed, ref } from "vue";
import { Coffee, Minus, Plus, Search, ShoppingBag, X } from "lucide-vue-next";
import { currency, type Category, type Product } from "./api";
import ProductPhoto from "./ProductPhoto.vue";

const props = defineProps<{
  products: Product[];
  categories: Category[];
  cart: Record<number, number>;
  loading: boolean;
  busy: boolean;
  error: string;
  orderError: string;
}>();
const emit = defineEmits<{
  change: [id: number, delta: number];
  order: [];
  clear: [];
  retry: [];
}>();
const filter = ref("全部");
const search = ref("");
const cartOpen = ref(false);
const browse = ref<HTMLElement>();
const displayed = computed(() => {
  const query = search.value.toLowerCase().trim();
  return props.products.filter(
    (product) =>
      (filter.value === "全部" || product.category === filter.value) &&
      (!query ||
        (product.name + " " + (product.description || ""))
          .toLowerCase()
          .includes(query)),
  );
});
const lines = computed(() =>
  Object.entries(props.cart).flatMap(([key, quantity]) => {
    const product = props.products.find((item) => item.id === Number(key));
    return product ? [{ product, quantity }] : [];
  }),
);
const total = computed(
  () =>
    lines.value.reduce(
      (sum, line) =>
        sum + Math.round(Number(line.product.price) * 100) * line.quantity,
      0,
    ) / 100,
);
const count = computed(() =>
  lines.value.reduce((sum, line) => sum + line.quantity, 0),
);
</script>

<template>
  <section class="hero">
    <div class="hero-copy">
      <span class="hero-kicker"><span></span> MELLOW COFFEE</span>
      <h1>好咖啡，<br />慢时光<span class="hero-period">。</span></h1>
      <p>从浓缩到手作特调，选一杯合你心情的咖啡。</p>
      <button
        class="button primary hero-button"
        @click="browse?.scrollIntoView({ behavior: 'smooth' })"
      >
        浏览菜单
      </button>
    </div>
    <img
      class="hero-photo"
      src="/images/hero.png"
      alt="木桌上有一杯手作拿铁和一杯冰咖啡"
      fetchpriority="high"
    />
  </section>

  <section ref="browse" class="market" id="menu">
    <div class="catalog">
      <div class="section-head menu-heading">
        <div>
          <span class="eyebrow">THE MENU</span>
          <h2>门店菜单</h2>
        </div>
        <label class="search"
          ><Search :size="18" /><input
            v-model="search"
            autocomplete="off"
            placeholder="搜索饮品"
            aria-label="搜索菜单"
        /></label>
      </div>
      <div class="category-list" role="group" aria-label="菜单分类">
        <button
          v-for="name in [
            '全部',
            ...categories.map((category) => category.name),
          ]"
          :key="name"
          :class="{ selected: filter === name }"
          :aria-pressed="filter === name"
          @click="filter = name"
        >
          {{ name }}
        </button>
      </div>
      <div v-if="loading" class="empty-block">正在读取菜单…</div>
      <div v-else-if="error" class="empty-block" role="alert">
        {{ error }}
        <button class="button secondary" @click="emit('retry')">重试</button>
      </div>
      <div v-else-if="!displayed.length" class="empty-block">
        没有符合条件的饮品。
      </div>
      <div v-else class="product-grid">
        <article
          v-for="product in displayed"
          :key="product.id"
          class="product-card"
        >
          <div class="product-media">
            <ProductPhoto
              :key="product.image_path"
              :name="product.name"
              :path="product.image_path"
            />
            <span v-if="!product.available" class="sold-label">暂时售罄</span>
          </div>
          <div class="product-body">
            <h3>{{ product.name }}</h3>
            <p>{{ product.description || product.category }}</p>
            <div class="product-foot">
              <span>{{ currency(product.price) }}</span>
              <button
                class="icon-button add-product"
                :disabled="!product.available"
                :aria-label="'添加' + product.name"
                @click="emit('change', product.id, 1)"
              >
                <Plus :size="21" />
              </button>
            </div>
          </div>
        </article>
      </div>
    </div>

    <button
      v-if="count"
      class="button primary mobile-bag"
      @click="cartOpen = !cartOpen"
    >
      <ShoppingBag :size="18" /> 查看购物袋 <span>{{ count }}</span>
    </button>
    <aside class="cart" :class="{ 'cart-open': cartOpen }" aria-label="购物袋">
      <div class="cart-heading">
        <div>
          <ShoppingBag :size="20" />
          <h2>我的订单</h2>
        </div>
        <button v-if="count" class="text-button" @click="emit('clear')">
          清空</button
        ><button
          v-if="cartOpen"
          class="icon-button mobile-close"
          @click="cartOpen = false"
          aria-label="关闭购物袋"
        >
          <X :size="20" />
        </button>
      </div>
      <div v-if="!count" class="cart-empty">
        <span><Coffee :size="30" :stroke-width="1.4" /></span
        ><strong>还没选好喝什么？</strong>
        <p>把喜欢的饮品加入购物袋。</p>
      </div>
      <ul v-else class="cart-lines">
        <li v-for="line in lines" :key="line.product.id">
          <div>
            <strong>{{ line.product.name }}</strong
            ><small>{{ currency(line.product.price) }}</small>
          </div>
          <div class="stepper">
            <button
              :aria-label="'减少' + line.product.name"
              @click="emit('change', line.product.id, -1)"
            >
              <Minus :size="15" /></button
            ><span>{{ line.quantity }}</span
            ><button
              :aria-label="'增加' + line.product.name"
              @click="emit('change', line.product.id, 1)"
            >
              <Plus :size="15" />
            </button>
          </div>
        </li>
      </ul>
      <div class="cart-total">
        <span>订单合计</span><strong>{{ currency(total) }}</strong>
      </div>
      <p v-if="orderError" class="alert cart-alert" role="alert">
        {{ orderError }}
      </p>
      <button
        class="button primary checkout"
        :disabled="!count || busy"
        @click="emit('order')"
      >
        {{ busy ? "提交中…" : "确认下单" }}
      </button>
    </aside>
  </section>
</template>
