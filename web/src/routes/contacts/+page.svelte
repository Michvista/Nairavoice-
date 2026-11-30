<script lang="ts">
  import { ApiError, type Bank, type Beneficiary } from '$lib/api';
  import PageHeader from '$lib/components/PageHeader.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import { onMount } from 'svelte';

  const { api, say } = session;

  let contacts = $state<Beneficiary[]>([]);
  let banks = $state<Bank[]>([]);
  let loading = $state(true);
  let adding = $state(false);
  let form = $state({ nickname: '', account_number: '', bank_code: '' });
  let checkedName = $state('');
  let checking = $state(false);
  let saving = $state(false);
  let formError = $state('');

  onMount(async () => {
    try {
      [contacts, banks] = await Promise.all([api.beneficiaries(), api.banks()]);
    } finally {
      loading = false;
    }
  });

  function sorted(list: Beneficiary[]): Beneficiary[] {
    return [...list].sort((a, b) => a.nickname.localeCompare(b.nickname));
  }

  function startAdding() {
    adding = true;
    say('Add a contact. Type the name you will say, then choose their bank and type the account number.');
  }

  function stopAdding() {
    adding = false;
    form = { nickname: '', account_number: '', bank_code: '' };
    checkedName = '';
    formError = '';
  }

  async function checkName() {
    checkedName = '';
    formError = '';
    if (form.account_number.length !== 10 || !form.bank_code) return;
    checking = true;
    try {
      const result = await api.enquiry(form.account_number, form.bank_code);
      checkedName = result.account_name;
      say(`${result.account_name.toLowerCase()}, ${result.bank_name}.`);
    } catch (error) {
      formError = error instanceof ApiError ? (error.speech?.text ?? 'Account not found.') : 'Could not check the account.';
      say(formError);
    } finally {
      checking = false;
    }
  }

  async function save(event: SubmitEvent) {
    event.preventDefault();
    saving = true;
    try {
      const saved = await api.saveBeneficiary(form.nickname.trim(), form.account_number, form.bank_code);
      contacts = sorted([...contacts.filter((c) => c.id !== saved.id), saved]);
      say(`${saved.nickname} saved. You can now say: send money to ${saved.nickname}.`);
      stopAdding();
    } catch (error) {
      formError = error instanceof ApiError ? (error.speech?.text ?? 'Could not save.') : 'Could not save.';
      say(formError);
    } finally {
      saving = false;
    }
  }

  async function remove(contact: Beneficiary) {
    if (!confirm(`Remove ${contact.nickname} from your contacts?`)) return;
    try {
      await api.deleteBeneficiary(contact.id);
      contacts = contacts.filter((c) => c.id !== contact.id);
      say(`${contact.nickname} removed.`);
    } catch (error) {
      say(error instanceof ApiError ? (error.speech?.text ?? 'Could not remove.') : 'Could not remove.');
    }
  }
</script>

<PageHeader guide="contacts" title="Contacts" subtitle="People you pay often" />

<div class="relative z-10 mx-auto -mt-10 flex max-w-xl flex-col gap-5 px-5">
  {#if adding}
    <form class="card flex flex-col gap-4 p-5" onsubmit={save} aria-labelledby="add-title">
      <h2 id="add-title" class="text-xl font-bold">New contact</h2>
      <label class="flex flex-col gap-1 font-semibold">
        Name you will say
        <input bind:value={form.nickname} required maxlength="64" placeholder="Mama Nkechi" class="min-h-14 rounded-xl border-2 border-line bg-card px-3 text-lg font-normal" />
      </label>
      <label class="flex flex-col gap-1 font-semibold">
        Bank
        <select bind:value={form.bank_code} required onchange={checkName} class="min-h-14 rounded-xl border-2 border-line bg-card px-3 text-lg font-normal">
          <option value="" disabled>Choose a bank</option>
          {#each banks as bank}<option value={bank.code}>{bank.name}</option>{/each}
        </select>
      </label>
      <label class="flex flex-col gap-1 font-semibold">
        Account number
        <input
          bind:value={form.account_number}
          required
          inputmode="numeric"
          pattern={'[0-9]{10}'}
          maxlength="10"
          oninput={checkName}
          placeholder="10 digits"
          class="min-h-14 rounded-xl border-2 border-line bg-card px-3 text-xl font-normal tracking-widest"
        />
      </label>
      {#if checking}<p class="text-muted" role="status">Checking the name with the bank</p>{/if}
      {#if checkedName}
        <p class="flex items-center gap-2 text-lg font-bold text-success" role="status"><Icon name="check" size={22} /> {checkedName}</p>
      {/if}
      {#if formError}<p class="font-semibold text-danger" role="alert">{formError}</p>{/if}
      <div class="grid grid-cols-2 gap-3">
        <button type="button" class="min-h-14 rounded-full border-2 border-line text-lg font-semibold" onclick={stopAdding}>Cancel</button>
        <button type="submit" disabled={!checkedName || !form.nickname.trim() || saving} class="min-h-14 rounded-full bg-primary text-lg font-semibold text-on-primary disabled:opacity-50">
          {saving ? 'Saving' : 'Save'}
        </button>
      </div>
    </form>
  {:else}
    <button type="button" class="card flex min-h-20 items-center gap-4 p-5 text-left" onclick={startAdding}>
      <span class="flex size-12 items-center justify-center rounded-full bg-primary text-on-primary"><Icon name="plus" size={26} /></span>
      <span class="flex-1">
        <span class="block text-lg font-semibold">Add a contact</span>
        <span class="block text-muted">Their bank and account number</span>
      </span>
    </button>
  {/if}

  <section class="card p-5" aria-labelledby="list-title">
    <h2 id="list-title" class="mb-2 flex items-center gap-3 text-xl font-bold">
      <Icon name="contacts" size={24} class="text-primary" /> Saved
      {#if !loading}<span class="text-base font-normal text-muted">({contacts.length})</span>{/if}
    </h2>
    {#if loading}
      <p class="text-muted" role="status">Loading</p>
    {:else if contacts.length === 0}
      <p class="text-muted">No contacts yet. Add someone above, or tick "Save as a contact" when you pay someone new.</p>
    {/if}
    <ul class="flex flex-col divide-y divide-line">
      {#each contacts as contact (contact.id)}
        <li class="flex flex-col gap-3 py-4">
          <div class="flex items-center gap-3">
            <span class="flex size-12 shrink-0 items-center justify-center rounded-full bg-soft text-lg font-bold text-primary" aria-hidden="true">
              {contact.nickname.charAt(0).toUpperCase()}
            </span>
            <span class="min-w-0 flex-1">
              <span class="block text-lg font-semibold">{contact.nickname}</span>
              <span class="block text-muted">{contact.account_name}</span>
              <span class="block text-sm text-muted">{contact.bank_name}, {contact.account_number}</span>
            </span>
          </div>
          <div class="grid grid-cols-[1fr_auto] gap-2 pl-15">
            <a
              href="/send?to={contact.id}"
              class="flex min-h-12 items-center justify-center gap-2 rounded-full bg-primary px-4 font-semibold text-on-primary"
              aria-label="Send money to {contact.nickname}"
            >
              <Icon name="send" size={20} /> Send
            </a>
            <button
              type="button"
              class="flex min-h-12 items-center gap-1 rounded-full border-2 border-line px-4 font-semibold text-muted"
              aria-label="Remove {contact.nickname}"
              onclick={() => remove(contact)}
            >
              <Icon name="close" size={18} /> Remove
            </button>
          </div>
        </li>
      {/each}
    </ul>
  </section>
</div>
