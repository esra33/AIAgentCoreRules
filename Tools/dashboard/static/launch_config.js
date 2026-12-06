const button = document.querySelector('#open-launch-config');
const dialog = document.querySelector('#launch-config');
const form = dialog.querySelector('form');
const agent = form.elements.agent_source;
const model = form.elements.default_model;
const custom = form.elements.custom_model;
const status = dialog.querySelector('[role="status"]');
const save = form.querySelector('[type="submit"]');
let choices = {};

function showCustom() {
  custom.parentElement.hidden = model.value !== 'custom';
  custom.required = !custom.parentElement.hidden;
}

function showModels(savedModel) {
  const presets = choices[agent.value] || [];
  model.replaceChildren(new Option('Automatic', ''));
  for (const preset of presets) model.add(new Option(preset, 'preset:' + preset));
  if (agent.value !== 'auto') model.add(new Option('Custom model ID', 'custom'));
  model.disabled = agent.value === 'auto';
  model.value = !savedModel ? '' : presets.includes(savedModel) ? 'preset:' + savedModel : 'custom';
  custom.value = model.value === 'custom' ? savedModel : '';
  showCustom();
}

agent.addEventListener('change', () => showModels(null));
model.addEventListener('change', showCustom);
dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close());

button.addEventListener('click', async () => {
  button.disabled = true;
  status.textContent = 'Loading…';
  save.disabled = agent.disabled = model.disabled = true;
  custom.parentElement.hidden = true;
  dialog.showModal();
  try {
    const response = await fetch('/api/config', {cache: 'no-store'});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    choices = data.model_choices;
    agent.value = data.config.agent_source;
    showModels(data.config.default_model);
    status.textContent = data.warning || '';
    save.disabled = agent.disabled = false;
    if (dialog.open) agent.focus();
  } catch (error) {
    status.textContent = 'Could not load settings. ' + error.message;
  } finally {
    button.disabled = false;
    if (!dialog.open) button.focus();
  }
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  save.disabled = agent.disabled = model.disabled = custom.disabled = true;
  button.disabled = true;
  status.textContent = 'Saving…';
  try {
    const response = await fetch('/api/config', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        agent_source: agent.value,
        default_model: model.value === 'custom' ? custom.value.trim() : model.value.slice(7) || null
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    dialog.close();
  } catch (error) {
    status.textContent = 'Could not save settings. ' + error.message;
  } finally {
    save.disabled = agent.disabled = custom.disabled = false;
    model.disabled = agent.value === 'auto';
    button.disabled = false;
    if (!dialog.open) button.focus();
  }
});
