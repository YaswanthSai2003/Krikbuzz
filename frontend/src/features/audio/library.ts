// Clip positions in seconds inside commentator.mp3.
export const bank: Record<string, { text: string; start: number; duration: number }[]> = {
  start: [
    {
      text: 'Welcome to the cricket.',
      start: 0.16,
      duration: 1.55688,
    },
  ],
  '1': [
    {
      text: "They'll take the single.",
      start: 1.87688,
      duration: 1.46819,
    },
    {
      text: 'Just the one.',
      start: 8.32575,
      duration: 1.15641,
    },
    {
      text: 'Another run to the total.',
      start: 12.80831,
      duration: 1.50844,
    },
    {
      text: 'They get one.',
      start: 31.09134,
      duration: 0.89816,
    },
  ],
  '0': [
    {
      text: 'No run there.',
      start: 3.50506,
      duration: 1.12884,
    },
    {
      text: "That's a dot ball.",
      start: 9.64216,
      duration: 1.29025,
    },
    {
      text: 'No way through this time.',
      start: 15.95056,
      duration: 1.51303,
    },
    {
      text: "And there's no run.",
      start: 24.97984,
      duration: 1.20206,
    },
  ],
  '2': [
    {
      text: 'And they come back for two.',
      start: 4.79391,
      duration: 1.58606,
    },
    {
      text: 'They pick up a couple.',
      start: 23.62034,
      duration: 1.1995,
    },
  ],
  '4': [
    {
      text: 'Beautifully played for four!',
      start: 6.53997,
      duration: 1.62578,
    },
    {
      text: 'All the way for four!',
      start: 19.14194,
      duration: 1.39669,
    },
    {
      text: 'Four more!',
      start: 32.1495,
      duration: 0.87469,
    },
  ],
  '6': [
    {
      text: "Oh, that's enormous! Six!",
      start: 11.09241,
      duration: 1.55591,
    },
    {
      text: "That's gone all the way!",
      start: 27.98062,
      duration: 1.52797,
    },
    {
      text: 'Over the rope for six!',
      start: 33.18419,
      duration: 1.42969,
    },
  ],
  W: [
    {
      text: "Got him! He's gone!",
      start: 14.47675,
      duration: 1.31381,
    },
    {
      text: "That's the wicket they wanted!",
      start: 26.34191,
      duration: 1.47872,
    },
    {
      text: "And he's out!",
      start: 34.77387,
      duration: 0.89244,
    },
  ],
  '3': [
    {
      text: "They've run three.",
      start: 17.62359,
      duration: 1.35834,
    },
  ],
  Wd: [
    {
      text: "That's been called wide.",
      start: 20.69862,
      duration: 1.52737,
    },
  ],
  Nb: [
    {
      text: "It's a no ball.",
      start: 22.386,
      duration: 1.07434,
    },
  ],
  over: [
    {
      text: 'And that ends the over.',
      start: 29.66859,
      duration: 1.26275,
    },
  ],
  innings: [
    {
      text: "And that's the innings.",
      start: 35.82631,
      duration: 1.28056,
    },
  ],
  finish: [
    {
      text: 'That settles it! Game over.',
      start: 37.26687,
      duration: 1.42347,
    },
  ],
}
