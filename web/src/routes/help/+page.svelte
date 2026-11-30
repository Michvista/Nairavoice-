<script lang="ts">
  import PageHeader from '$lib/components/PageHeader.svelte';
  import Icon, { type IconName } from '$lib/icons/Icon.svelte';

  const features: { icon: IconName; name: string; what: string; say?: string }[] = [
    { icon: 'send', name: 'Talk to Pay', what: 'Send money by voice. The name as the bank holds it, the amount in words and the fee are read back, then you approve with your PIN.', say: 'Send two thousand to Bisi' },
    { icon: 'balance', name: 'Check balance', what: 'Hear your balance. NairaVoice asks before saying amounts out loud.', say: "What's my balance?" },
    { icon: 'airtime', name: 'Buy airtime', what: 'Top up any network for yourself, approved with your PIN.', say: 'Buy five hundred MTN airtime' },
    { icon: 'repeat', name: 'Last transactions', what: 'Hear your recent payments with who, how much and when.', say: 'Read my last five transactions' },
    { icon: 'eye', name: 'Naira Eye', what: 'Point the camera at a note to hear its value and feel its own vibration pattern. On the phone app it works offline.', say: 'What note is this?' },
    { icon: 'balance', name: 'Count my money', what: 'Show notes one after another and hear the running total.', say: 'Count my money' },
    { icon: 'alert', name: 'Read My Money', what: 'Bank SMS alerts read in plain words, on the phone app, so your messages never leave your phone.', say: 'Read my last alert' },
    { icon: 'shield', name: 'Scam Guard', what: 'Warns you when a message asks for your PIN, BVN or OTP, pushes a link, or promises a prize, and says why.', say: 'Is this message real?' },
    { icon: 'helper', name: 'Trusted Helper', what: 'Someone you choose can ask to send money for you, within your limit. Nothing moves until you approve with your PIN.', say: 'Add a helper' },
    { icon: 'language', name: 'Five languages', what: 'English, Pidgin, Yorùbá, Hausa and Igbo, with English numbers understood in every language.' },
    { icon: 'talk', name: 'Repeat, cancel, help', what: 'Ask for anything again, stop at any time, or hear a numbered menu.', say: 'Say that again' },
    { icon: 'auditor', name: 'Bank App Auditor', what: 'For banks: scores an Android banking app for screen reader problems and explains each fix.' }
  ];

  const safety = [
    'Your PIN is never spoken, shown or stored on the phone. It is checked on the server and three wrong tries lock it for ten minutes.',
    'Every payment is read back before you approve it. Voice alone can never move money.',
    'Amounts above your own limit need you to say yes as well as enter your PIN.',
    'Your voice is used only while you hold the button and is never stored.',
    'Removing your helper never needs a PIN, so you can do it at any time.'
  ];
</script>

<PageHeader title="Help" subtitle="What NairaVoice can do, and how it keeps you safe" />

<div class="relative z-10 mx-auto -mt-10 flex max-w-xl flex-col gap-5 px-5">
  <section class="card flex flex-col gap-4 p-5" aria-labelledby="safety-heading">
    <h2 id="safety-heading" class="flex items-center gap-3 text-xl font-bold"><Icon name="lock" size={26} class="text-primary" /> How your money is protected</h2>
    <ul class="flex flex-col gap-3">
      {#each safety as line}
        <li class="flex gap-3"><Icon name="check" size={22} class="mt-0.5 shrink-0 text-success" /><span>{line}</span></li>
      {/each}
    </ul>
  </section>

  <section aria-labelledby="features-heading" class="flex flex-col gap-3">
    <h2 id="features-heading" class="text-xl font-bold">Everything NairaVoice can do</h2>
    {#each features as feature}
      <article class="card flex gap-4 p-5">
        <span class="flex size-12 shrink-0 items-center justify-center rounded-full bg-soft text-primary"><Icon name={feature.icon} size={26} /></span>
        <div>
          <h3 class="text-lg font-semibold">{feature.name}</h3>
          <p class="text-muted">{feature.what}</p>
          {#if feature.say}<p class="mt-2 font-medium text-primary">Say: "{feature.say}"</p>{/if}
        </div>
      </article>
    {/each}
  </section>

</div>
