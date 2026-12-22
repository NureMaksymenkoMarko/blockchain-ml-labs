import {
  BrowserProvider, Contract, Interface,
  parseUnits, formatUnits, isAddress
} from "./vendor/ethers.min.js";

import { createIndexer } from "./indexer.js";

const $ = id => document.getElementById(id);

const statuses = [
  "Оплачено", "Виконано", "Спір",
  "Завершено", "Повернено", "Спір вирішено"
];

const errors = {
  InvalidAmount: "Некоректна сума.",
  InvalidAddress: "Некоректна адреса.",
  InvalidDeadline: "Некоректний термін.",
  InvalidDescription: "Некоректний опис послуги.",
  InvalidParticipants: "Некоректні учасники угоди.",
  InvalidStatus: "Дія недоступна у поточному стані.",
  UnauthorizedParticipant: "Ви не маєте права виконувати цю дію.",
  AccessControlUnauthorizedAccount: "Недостатньо прав доступу.",
  NotRegistered: "Учасник не зареєстрований.",
  AlreadyRegistered: "Користувач уже зареєстрований.",
  NothingToWithdraw: "Відсутні кошти для отримання.",
  DeadlineReached: "Термін виконання завершився.",
  DeadlineNotReached: "Термін ще не завершився.",
  ReviewPeriodEnded: "Період перевірки завершився.",
  ReviewPeriodNotEnded: "Період перевірки ще триває.",
  InvalidShare: "Некоректна частка виплати.",
  EnforcedPause: "Створення угод призупинено.",
  ERC20InsufficientBalance: "Недостатньо токенів EPT.",
  ERC20InsufficientAllowance: "Спочатку дозвольте депозит."
};

let ctx = null;
let busy = false;
let refreshing = false;
let offset = 0;

function message(text, failed = false) {
  $("status").textContent = text;
  $("status").dataset.error = String(failed);
}

function errorMessage(error) {
  if (error.code === 4001 || error.code === "ACTION_REJECTED") {
    return "Транзакцію відхилено користувачем.";
  }

  const data = error.data
    ?? error.info?.error?.data?.data
    ?? error.info?.error?.data;

  if (typeof data === "string" && ctx) {
    for (const contract of [ctx.escrow, ctx.registry, ctx.token]) {
      try {
        const parsed = contract.interface.parseError(data);
        if (parsed) return errors[parsed.name] ?? parsed.name;
      } catch {}
    }
  }

  return error.shortMessage || error.message || "Невідома помилка";
}

async function connect(request = true) {
  if (!window.ethereum) {
    message("Встановіть MetaMask.", true);
    return;
  }

  try {
    const accounts = await window.ethereum.request({
      method: request ? "eth_requestAccounts" : "eth_accounts"
    });

    if (!accounts.length) {
      ctx = null;
      $("account").textContent = "Не підключено";
      return;
    }

    const provider = new BrowserProvider(window.ethereum);

    const signer = await provider.getSigner();
    const account = await signer.getAddress();
    const network = await provider.getNetwork();
    const chainId = Number(network.chainId);

    if (![31337, 11155111].includes(chainId)) {
      throw new Error("Оберіть локальну мережу або Sepolia.");
    }

    const response = await fetch(`./deployments/${chainId}.json`, {
      cache: "no-store"
    });

    if (!response.ok) {
      throw new Error("Контракти не розгорнуто у вибраній мережі.");
    }

    const deployment = await response.json();

    if (deployment.chainId !== chainId) {
      throw new Error("Мережа контрактів не відповідає гаманцю.");
    }

    const token = new Contract(
      deployment.token, deployment.abis.token, signer
    );

    const registry = new Contract(
      deployment.registry, deployment.abis.registry, signer
    );

    const escrow = new Contract(
      deployment.escrow, deployment.abis.escrow, signer
    );

    if (await provider.getCode(deployment.escrow) === "0x") {
      throw new Error("Контракт не знайдено у мережі.");
    }

    ctx = {
      provider, signer, account, chainId,
      deployment, token, registry, escrow,
      indexer: createIndexer(provider, deployment, Interface)
    };

    offset = 0;

    $("network").value = String(chainId);
    $("account").textContent = account;

    message("Гаманець підключено.");

    await refresh();
  } catch (error) {
    ctx = null;
    message(errorMessage(error), true);
  }
}

async function transact(label, action) {
  if (!ctx || busy) return;

  busy = true;

  try {
    message(`${label}: очікування підпису`);

    const tx = await action();

    message(`${label}: очікування підтвердження`);

    const receipt = await tx.wait();

    if (receipt.status !== 1) {
      throw new Error("Транзакцію не виконано.");
    }

    message(`${label}: підтверджено. ${tx.hash}`);

    await refresh();
  } catch (error) {
    message(errorMessage(error), true);
  } finally {
    busy = false;
  }
}

function button(label, parent, action) {
  const element = document.createElement("button");
  element.textContent = label;
  element.onclick = action;
  parent.append(element);
  return element;
}

function paragraph(parent, value) {
  const element = document.createElement("p");
  element.textContent = value;
  parent.append(element);
}

function renderDeal(deal, state, now) {
  const card = document.createElement("article");
  card.className = "deal";

  const title = document.createElement("h3");
  title.textContent = `Угода №${deal.id} — ${statuses[Number(deal.status)]}`;
  card.append(title);

  paragraph(card, deal.description);
  paragraph(card, `Сума: ${formatUnits(deal.amount, 18)} EPT`);
  paragraph(card, `Замовник: ${deal.customer}`);
  paragraph(card, `Виконавець: ${deal.provider}`);
  paragraph(card, `Дедлайн: ${new Date(Number(deal.deadline) * 1000).toLocaleString("uk-UA")}`);

  if (deal.reviewDeadline > 0n) {
    paragraph(card,
      `Перевірка до: ${new Date(Number(deal.reviewDeadline) * 1000).toLocaleString("uk-UA")}`
    );
  }

  const actions = document.createElement("div");
  actions.className = "controls";
  card.append(actions);

  const customer = deal.customer.toLowerCase() === ctx.account.toLowerCase();
  const provider = deal.provider.toLowerCase() === ctx.account.toLowerCase();

  const run = (label, method) =>
    button(label, actions, () => transact(label, method));

  if (deal.status === 0n) {
    if (provider && now < deal.deadline) {
      run("Позначити виконаною", () => ctx.escrow.markDelivered(deal.id));
    }
    if (now >= deal.deadline) {
      run("Повернути депозит", () => ctx.escrow.refundExpired(deal.id));
    }
  }

  if (deal.status === 1n) {
    if (customer) {
      run("Підтвердити", () => ctx.escrow.confirmCompletion(deal.id));
    }
    if ((customer || provider) && now < deal.reviewDeadline) {
      run("Відкрити спір", () => ctx.escrow.openDispute(deal.id));
    }
    if (now >= deal.reviewDeadline) {
      run("Завершити угоду", () => ctx.escrow.completeAfterReview(deal.id));
    }
  }

  if (deal.status === 2n && state.arbiter && !customer && !provider) {
    const share = document.createElement("input");
    share.type = "number";
    share.min = "0";
    share.max = "100";
    share.value = "60";
    share.setAttribute("aria-label", "Частка виконавця, відсотки");

    actions.append(share);

    run("Вирішити спір (% виконавцю)", () => {
      const value = Number(share.value);
      if (!Number.isFinite(value) || value < 0 || value > 100) {
        throw new Error("Вкажіть частку від 0 до 100%");
      }
      return ctx.escrow.resolveDispute(deal.id, Math.round(value * 100));
    });
  }

  return card;
}

async function refresh() {
  if (!ctx || refreshing) return;

  refreshing = true;
  const current = ctx;

  try {
    const { account, token, registry, escrow, provider } = current;

    const [balance, registered, pending, count, paused,
      admin, arbiter, minter, block] = await Promise.all([
      token.balanceOf(account),
      registry.isRegistered(account),
      escrow.pendingWithdrawals(account),
      escrow.dealCount(),
      escrow.paused(),
      escrow.hasRole(await escrow.DEFAULT_ADMIN_ROLE(), account),
      escrow.hasRole(await escrow.ARBITER_ROLE(), account),
      token.hasRole(await token.MINTER_ROLE(), account),
      provider.getBlock("latest")
    ]);

    if (ctx !== current) return;

    $("balance").textContent = `Баланс: ${formatUnits(balance, 18)} EPT`;
    $("pending").textContent = `Доступно: ${formatUnits(pending, 18)} EPT`;
    $("register").disabled = registered;
    $("withdraw").disabled = pending === 0n;
    $("create").disabled = paused || !registered;

    $("role").textContent = [
      "Користувач",
      admin && "Адміністратор",
      arbiter && "Арбітр",
      minter && "Емітент"
    ].filter(Boolean).join(" · ");

    $("admin").hidden = !admin && !minter;
    $("pause").disabled = !admin || paused;
    $("unpause").disabled = !admin || !paused;
    $("mint").disabled = !minter;
    $("paused").textContent = paused ? "Систему призупинено" : "Система активна";

    const rep = registered ? await registry.getReputation(account) : null;

    $("reputation").textContent = rep
      ? `Завершені: ${rep.completedDeals} | Повернення: ${rep.refundedDeals} | Спори: ${rep.resolvedDeals}`
      : "Репутація: необхідна реєстрація";

    const deals = await escrow.getDeals(offset, 20);
    $("deals").replaceChildren();

    for (const deal of deals) {
      $("deals").append(renderDeal(
        deal, { arbiter }, BigInt(block.timestamp)
      ));
    }

    if (!deals.length) paragraph($("deals"), "Угод ще немає.");

    $("prev").disabled = offset === 0;
    $("next").disabled = BigInt(offset + 20) >= count;

    try {
      let report = null;

      if (current.chainId === 31337) {
        try {
          const response = await fetch("./api/events", { cache: "no-store" });
          if (response.ok) {
            const result = await response.json();
            if (result.chainId === current.chainId) report = result;
          }
        } catch {}
      }

      if (!report) report = await current.indexer.sync();

      $("indexStatus").textContent = `Проіндексовано до блоку ${report.indexedBlock}`;
      $("history").replaceChildren();

      for (const event of report.events) {
        const row = document.createElement("div");
        row.className = "event";
        const heading = document.createElement("strong");
        heading.textContent = `${event.contract}: ${event.event}`;
        row.append(heading);
        paragraph(row, `Блок ${event.block} — ${event.tx}`);
        paragraph(row, event.args.map(a => `${a.name}: ${a.value}`).join(" | "));
        $("history").append(row);
      }
    } catch {
      $("indexStatus").textContent = "Індексатор тимчасово недоступний.";
    }
  } catch (error) {
    if (ctx === current) message(errorMessage(error), true);
  } finally {
    refreshing = false;
  }
}

$("connect").onclick = () => connect();

$("switch").onclick = async () => {
  if (!window.ethereum) return message("Встановіть MetaMask.", true);

  const chainId = Number($("network").value);
  const hex = `0x${chainId.toString(16)}`;

  try {
    await window.ethereum.request({
      method: "wallet_switchEthereumChain",
      params: [{ chainId: hex }]
    });

    await connect(false);
  } catch (error) {
    if (error.code === 4902 && chainId === 31337) {
      try {
        await window.ethereum.request({
          method: "wallet_addEthereumChain",
          params: [{
            chainId: hex,
            chainName: "Hardhat Local",
            rpcUrls: ["http://127.0.0.1:8545"],
            nativeCurrency: { name: "Ether", symbol: "ETH", decimals: 18 }
          }]
        });

        await connect(false);
      } catch (e) { message(errorMessage(e), true); }
    } else {
      message(errorMessage(error), true);
    }
  }
};

$("register").onclick = () =>
  transact("Реєстрація", () => ctx.registry.register());

$("approve").onclick = () =>
  transact("Дозвіл депозиту", () =>
    ctx.token.approve(ctx.deployment.escrow, parseUnits($("amount").value, 18))
  );

$("create").onclick = () =>
  transact("Створення угоди", async () => {
    const address = $("provider").value.trim();
    const hours = Number($("hours").value);
    const description = $("description").value.trim();

    if (!isAddress(address)) throw new Error("Некоректна адреса виконавця.");
    if (!Number.isInteger(hours) || hours < 1 || hours > 8760) {
      throw new Error("Термін має бути від 1 до 8760 годин.");
    }

    if (new TextEncoder().encode(description).length > 256) {
      throw new Error("Опис довший за 256 байтів.");
    }

    const block = await ctx.provider.getBlock("latest");

    return ctx.escrow.createDeal(
      address,
      parseUnits($("amount").value, 18),
      block.timestamp + hours * 3600,
      description
    );
  });

$("withdraw").onclick = () =>
  transact("Отримання виплати", () => ctx.escrow.withdraw());

$("pause").onclick = () =>
  transact("Призупинення", () => ctx.escrow.pause());

$("unpause").onclick = () =>
  transact("Поновлення", () => ctx.escrow.unpause());

$("mint").onclick = () =>
  transact("Випуск токенів", () =>
    ctx.token.mint(
      $("recipient").value.trim(),
      parseUnits($("mintAmount").value, 18)
    )
  );

$("refresh").onclick = refresh;
$("prev").onclick = () => { offset = Math.max(0, offset - 20); refresh(); };
$("next").onclick = () => { offset += 20; refresh(); };

window.ethereum?.on("accountsChanged", () => connect(false));
window.ethereum?.on("chainChanged", () => connect(false));

setInterval(refresh, 5000);

connect(false);
