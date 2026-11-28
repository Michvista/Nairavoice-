<script lang="ts">
  let { label, description, checked, onchange }: { label: string; description?: string; checked: boolean; onchange: (value: boolean) => void } =
    $props();
</script>

<button type="button" role="switch" aria-checked={checked} class="flex w-full items-center justify-between gap-4 text-left" onclick={() => onchange(!checked)}>
  <span>
    <span class="block text-lg font-semibold">{label}</span>
    {#if description}<span class="block text-muted">{description}</span>{/if}
  </span>
  <span class="relative h-8 w-14 shrink-0 rounded-full transition-colors {checked ? 'bg-primary' : 'bg-line'}" aria-hidden="true">
    <span class="absolute top-1 size-6 rounded-full bg-card shadow transition-all {checked ? 'left-7' : 'left-1'}"></span>
  </span>
</button>
