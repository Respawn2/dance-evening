import { flushPromises, mount } from '@vue/test-utils';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { ApiError } from '@/api/errors.js';
import { createRegistration } from '@/api/registrations.js';
import RegistrationForm from '@/components/RegistrationForm.vue';

vi.mock('@/api/registrations.js', () => ({ createRegistration: vi.fn() }));

const PROBLEMS = 'https://api.evenings.example/problems/';

const DANCE = {
  id: 'eeeeeeee-0000-4000-8000-000000000001',
  starts_at: '2030-11-15T20:00:00+00:00',
  status: 'announced',
  allowed_dance_roles: ['leader', 'follower'],
  price_leader_rub: 700,
  price_follower_rub: 500,
};

const QUIZ = {
  id: 'eeeeeeee-0000-4000-8000-000000000002',
  starts_at: '2030-11-18T19:00:00+00:00',
  status: 'announced',
  allowed_dance_roles: [],
  price_leader_rub: 500,
  price_follower_rub: 500,
};

const REGISTRATION = {
  id: 'rrrrrrrr-0000-4000-8000-000000000001',
  evening_id: DANCE.id,
  status: 'active',
  dance_role: 'follower',
};

beforeEach(() => {
  vi.mocked(createRegistration).mockReset();
});

function mountForm(evening = DANCE) {
  return mount(RegistrationForm, { props: { evening } });
}

async function submitForm(wrapper) {
  await wrapper.get('form').trigger('submit');
  await flushPromises();
}

describe('RegistrationForm', () => {
  it('танцевальный вечер: кнопка недоступна, пока не выбрана роль, цены у ролей', async () => {
    const wrapper = mountForm();
    const button = wrapper.get('button[type="submit"]');

    expect(wrapper.findAll('input[type="radio"]')).toHaveLength(2);
    expect(wrapper.text()).toMatch('Ведущий — 700');
    expect(wrapper.text()).toMatch('Ведомая — 500');
    expect(button.element.disabled).toBe(true);

    await wrapper.get('input[value="follower"]').setValue();

    expect(button.element.disabled).toBe(false);
  });

  it('нетанцевальный вечер: без ролей, запись с пустой ролью и ключом', async () => {
    vi.mocked(createRegistration).mockResolvedValue({ ...REGISTRATION, evening_id: QUIZ.id });
    const wrapper = mountForm(QUIZ);
    expect(wrapper.findAll('input[type="radio"]')).toHaveLength(0);

    await submitForm(wrapper);

    expect(createRegistration).toHaveBeenCalledWith(QUIZ.id, null, expect.any(String));
    expect(wrapper.emitted('registered')[0]).toEqual([{ ...REGISTRATION, evening_id: QUIZ.id }]);
  });

  it('ключ идемпотентности сохраняется на повтор и меняется при смене роли', async () => {
    vi.mocked(createRegistration)
      .mockRejectedValueOnce(new ApiError(0, { type: 'network' }))
      .mockResolvedValueOnce(REGISTRATION)
      .mockResolvedValueOnce(REGISTRATION);
    const wrapper = mountForm();
    await wrapper.get('input[value="follower"]').setValue();

    await submitForm(wrapper);
    expect(wrapper.get('[role="alert"]').text()).toMatch('Нет связи');
    await submitForm(wrapper);
    await wrapper.get('input[value="leader"]').setValue();
    await submitForm(wrapper);

    const keys = vi.mocked(createRegistration).mock.calls.map(([, role, key]) => ({ role, key }));
    expect(keys[0].key).toBe(keys[1].key);
    expect(keys[2].key).not.toBe(keys[1].key);
    expect(keys.map((item) => item.role)).toEqual(['follower', 'follower', 'leader']);
  });

  it('двойная отправка во время запроса не создаёт вторую запись', async () => {
    let resolve;
    vi.mocked(createRegistration).mockReturnValue(
      new Promise((done) => {
        resolve = done;
      }),
    );
    const wrapper = mountForm();
    await wrapper.get('input[value="follower"]').setValue();

    await wrapper.get('form').trigger('submit');
    expect(wrapper.get('button[type="submit"]').element.disabled).toBe(true);
    expect(wrapper.get('button[type="submit"]').text()).toBe('Записываем…');
    await wrapper.get('form').trigger('submit');

    expect(createRegistration).toHaveBeenCalledTimes(1);

    resolve(REGISTRATION);
    await flushPromises();
    expect(wrapper.emitted('registered')).toHaveLength(1);
    expect(wrapper.get('button[type="submit"]').element.disabled).toBe(false);
  });

  it('ошибки поля показываются у роли и помечают выбор', async () => {
    vi.mocked(createRegistration).mockRejectedValue(
      new ApiError(422, {
        type: `${PROBLEMS}validation-failed`,
        errors: [
          { field: 'dance_role', message: 'Выберите роль в паре' },
          { field: 'email', message: 'Не относится к форме' },
        ],
      }),
    );
    const wrapper = mountForm();
    await wrapper.get('input[value="leader"]').setValue();

    await submitForm(wrapper);

    expect(wrapper.get('#role-error').text()).toBe('Выберите роль в паре');
    expect(wrapper.text()).not.toMatch('Не относится к форме');
    expect(wrapper.get('input[value="leader"]').attributes('aria-invalid')).toBe('true');
    expect(wrapper.get('input[value="leader"]').attributes('aria-describedby')).toBe('role-error');
  });

  it('«уже записаны» — не ошибка для пользователя: экран сверяется с сервером', async () => {
    vi.mocked(createRegistration).mockRejectedValue(
      new ApiError(409, { type: `${PROBLEMS}already-registered` }),
    );
    const wrapper = mountForm();
    await wrapper.get('input[value="follower"]').setValue();

    await submitForm(wrapper);

    expect(wrapper.find('[role="alert"]').exists()).toBe(false);
    expect(wrapper.emitted('sync')).toHaveLength(1);
    expect(wrapper.emitted('registered')).toBeUndefined();
  });

  it('отменённый или начавшийся вечер не предлагает запись', () => {
    expect(
      mountForm({ ...DANCE, status: 'cancelled' }).get('button[type="submit"]').element.disabled,
    ).toBe(true);
    expect(
      mountForm({ ...DANCE, starts_at: '2000-01-01T20:00:00+00:00' }).get('button[type="submit"]')
        .element.disabled,
    ).toBe(true);
  });
});
