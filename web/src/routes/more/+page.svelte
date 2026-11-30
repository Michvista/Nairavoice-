<script lang="ts">
  import PageHeader from '$lib/components/PageHeader.svelte';
  import Icon, { type IconName } from '$lib/icons/Icon.svelte';

  const items: { href: string; icon: IconName; title: string; detail: string }[] = [
    { href: '/contacts', icon: 'contacts', title: 'Contacts', detail: 'Save the people you pay often' },
    { href: '/scam', icon: 'shield', title: 'Scam Guard', detail: 'Check a message before you reply' },
    { href: '/settings', icon: 'settings', title: 'Settings', detail: 'Language, speech, display and your helper' },
    { href: '/help', icon: 'help', title: 'Help', detail: 'Everything NairaVoice can do, and how it keeps you safe' }
  ];
</script>

<PageHeader title="More" />

<nav class="relative z-10 mx-auto -mt-10 flex max-w-xl flex-col gap-3 px-5" aria-label="More">
  {#each items as item}
    <a href={item.href} class="card flex min-h-20 items-center gap-4 p-5">
      <span class="flex size-12 shrink-0 items-center justify-center rounded-full bg-soft text-primary"><Icon name={item.icon} size={26} /></span>
      <span class="flex-1">
        <span class="block text-lg font-semibold">{item.title}</span>
        <span class="block text-muted">{item.detail}</span>
      </span>
      <Icon name="chevron" size={22} class="text-primary" />
    </a>
  {/each}
</nav>
