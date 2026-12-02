<script setup lang="ts">
import { computed, ref } from "vue";
import { Coffee } from "lucide-vue-next";

const props = defineProps<{ path?: string; name: string }>();
const failed = ref(false);
const slots: Record<string, string> = {
  "coffee-latte": "0% 0%",
  "coffee-americano": "50% 0%",
  "coffee-matcha": "100% 0%",
  "coffee-cappuccino": "0% 100%",
  "coffee-caramel": "50% 100%",
  "coffee-croissant": "100% 100%",
  "coffee-mocha": "0% 100%",
  "coffee-flat-white": "0% 0%",
  "coffee-cold-brew": "50% 0%",
};
const slot = computed(
  () =>
    slots[
      props.path
        ?.split("/")
        .pop()
        ?.replace(/\.[a-z]+$/i, "") || ""
    ],
);
</script>

<template>
  <div
    v-if="slot"
    class="product-photo atlas"
    role="img"
    :aria-label="name"
    :style="{ backgroundPosition: slot }"
  ></div>
  <img
    v-else-if="path && !failed"
    class="product-photo"
    :src="path"
    :alt="name"
    loading="lazy"
    @error="failed = true"
  />
  <div v-else class="product-photo photo-placeholder" aria-hidden="true">
    <Coffee :size="36" :stroke-width="1.35" />
  </div>
</template>
