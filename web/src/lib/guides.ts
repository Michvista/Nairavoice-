// The "How it works" guide for each page. Short steps, one idea each, in
// the words a first time user needs. Each step is also read aloud.
import type { IconName } from './icons/Icon.svelte';

export type GuideStep = { icon: IconName; title: string; body: string; examples?: string[] };
export type Guide = { title: string; steps: GuideStep[] };
export type GuideKey = 'home' | 'send' | 'account' | 'contacts' | 'eye' | 'scam' | 'settings';

export const GUIDES: Record<GuideKey, Guide> = {
  home: {
    title: 'How talking to NairaVoice works',
    steps: [
      {
        icon: 'mic',
        title: 'Tap to talk',
        body: 'Tap the big round button, say what you need, then tap again. You can also press and hold while you speak and let go when you finish. The first time, allow the microphone.',
        examples: ['Send two thousand to Bisi', "What's my balance?", 'Buy five hundred airtime']
      },
      {
        icon: 'speaker',
        title: 'Listen to the read back',
        body: 'Before any money moves, NairaVoice reads back the name as the bank holds it, the amount in words and the fee. If something is unclear, it asks you one short question.'
      },
      {
        icon: 'lock',
        title: 'Approve with your PIN',
        body: 'Enter your four digit PIN on the pad. It is never spoken or shown. Say "cancel" or press Cancel at any time and no money moves.'
      },
      {
        icon: 'balance',
        title: 'Quick actions',
        body: 'Tap Balance, Send money, Airtime or History if you prefer. Say "repeat" to hear the last thing again, or "help" for a numbered menu.'
      }
    ]
  },
  send: {
    title: 'How Send works',
    steps: [
      {
        icon: 'person',
        title: 'Choose who',
        body: 'Pick a saved contact, or tap Someone new and enter the bank and account number. NairaVoice checks the name with the bank and reads it to you.'
      },
      {
        icon: 'naira',
        title: 'Choose how much',
        body: 'Tap an amount or type your own. It is shown in words too, so you can be sure it is right.'
      },
      {
        icon: 'lock',
        title: 'Review, then your PIN',
        body: 'The review shows the name, bank, amount and fee in large text, and reads them aloud. Nothing moves until you enter your PIN. Spoken requests use the same review.'
      },
      {
        icon: 'airtime',
        title: 'Airtime',
        body: 'Choose Airtime at the top, pick your network and amount, then review and approve the same way.'
      }
    ]
  },
  account: {
    title: 'How your Account page works',
    steps: [
      {
        icon: 'hide',
        title: 'Your balance stays hidden',
        body: 'The balance is hidden until you tap Show, so people near you cannot read it. Tap Hear it to have it read aloud.'
      },
      {
        icon: 'repeat',
        title: 'Your history',
        body: 'Every payment in and out, newest first, with who, how much and when. Tap any line to hear it.'
      },
      {
        icon: 'contacts',
        title: 'Your contacts',
        body: 'Saved contacts have their own page. Open it from More, or from the Contacts link on Send.'
      },
      {
        icon: 'wallet',
        title: 'Your account details',
        body: 'Your account name, number and bank, and how to add money to your account when that is available.'
      }
    ]
  },
  contacts: {
    title: 'How contacts work',
    steps: [
      {
        icon: 'plus',
        title: 'Add someone once',
        body: 'Type the name you will say, choose their bank and type their account number. NairaVoice checks the name with the bank before you save, so you know it is the right person.'
      },
      {
        icon: 'mic',
        title: 'Then just say their name',
        body: 'On Home, say the name you saved. If two contacts share a name, NairaVoice asks which one.',
        examples: ['Send two thousand to Mama Nkechi']
      },
      {
        icon: 'send',
        title: 'Or tap Send',
        body: 'Each contact has a Send button that opens Send with them already chosen. When you pay someone new on Send, tick Save as a contact.'
      },
      {
        icon: 'close',
        title: 'Remove anyone',
        body: 'Tap the cross next to a contact to remove them. Your past payments to them stay in your history.'
      }
    ]
  },
  eye: {
    title: 'How Naira Eye works',
    steps: [
      {
        icon: 'eye',
        title: 'Point the camera at a note',
        body: 'Hold one note flat, about twenty centimetres from the camera, inside the frame. Either side works.'
      },
      {
        icon: 'check',
        title: 'It speaks only when sure',
        body: 'Naira Eye waits until it sees the same value several times in a row. If it cannot tell, it says "not sure" instead of guessing. Turn the note over and try again.'
      },
      {
        icon: 'vibrate',
        title: 'Feel the value',
        body: 'Each note has its own vibration. Short buzzes for small notes: one for five naira up to four for fifty. Long buzzes for big notes: one for one hundred up to four for one thousand.'
      },
      {
        icon: 'naira',
        title: 'Count your money',
        body: 'On Home, say "Count my money". Show your notes one after another and hear the running total.',
        examples: ['What note is this?', 'Count my money']
      }
    ]
  },
  scam: {
    title: 'How Scam Guard works',
    steps: [
      {
        icon: 'alert',
        title: 'Copy the message',
        body: 'Copy the SMS or WhatsApp message you are not sure about. On the phone app you can share it straight into NairaVoice.'
      },
      {
        icon: 'shield',
        title: 'Paste it and check',
        body: 'Paste it in the box and press Check message. NairaVoice reads the result aloud.'
      },
      {
        icon: 'speaker',
        title: 'Hear why',
        body: 'Every warning says why: it asks for your PIN, BVN or OTP, it pushes you to open a link, it promises a prize, or it claims to be a bank from a normal phone number.'
      },
      {
        icon: 'lock',
        title: 'Remember',
        body: 'Banks never ask for your PIN, BVN or OTP by text. Messages you check are not stored.'
      }
    ]
  },
  settings: {
    title: 'How Settings work',
    steps: [
      {
        icon: 'language',
        title: 'Language',
        body: 'Choose English, Pidgin, Yorùbá, Hausa or Igbo. English numbers are understood in every language.'
      },
      {
        icon: 'speaker',
        title: 'Speech',
        body: 'Choose whether amounts are said out loud without asking, and how fast NairaVoice speaks.'
      },
      {
        icon: 'contrast',
        title: 'Display and vibration',
        body: 'Switch to yellow on black or white on black for high contrast, make text larger, and turn vibration on or off.'
      },
      {
        icon: 'helper',
        title: 'Helper and safety',
        body: 'See or remove your trusted helper at any time, read how your money is protected, and find every feature with an example of what to say.'
      }
    ]
  }
};
