<!-- A labelled set of large options; announced to screen readers as a radio group. -->
<script lang="ts" generics="T extends string | number">
  let { label, options, value, onchange }: { label: string; options: { value: T; label: string }[]; value: T; onchange: (value: T) => void } =
    $props();
</script>

<div role="radiogroup" aria-label={label} class="grid gap-2" style="grid-template-columns: repeat({Math.min(options.length, 3)}, minmax(0, 1fr))">
  {#each options as option}
    {@const selected = option.value === value}
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      class="min-h-12 rounded-2xl border-2 px-3 font-semibold {selected ? 'border-primary bg-primary text-on-primary' : 'border-line bg-page text-ink'}"
      onclick={() => onchange(option.value)}>{option.label}</button
    >
  {/each}
</div>
