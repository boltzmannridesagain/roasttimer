// Run: node extension/sainsburys/choose.test.mjs. Checks how the extension picks a product, on real Sainsbury's labels.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import vm from 'node:vm'

const code = readFileSync(new URL('./content.js', import.meta.url), 'utf8').replace(/\nstart\(\)\s*$/, '\n')
const sandbox = { chrome: {}, location: { hash: '' }, history: {}, document: {}, setTimeout, console }
vm.createContext(sandbox)
vm.runInContext(code + '\nthis.choose = choose; this.productName = productName; this.packSize = packSize; this.packsNeeded = packsNeeded; this.packsFor = packsFor', sandbox)
const button = (label) => ({ getAttribute: () => label })

const milk = ['Add Sponsored, Nectar Price, Yazoo Chocolate Milk Drink 1L to basket',
  "Add Sainsbury's British Semi Skimmed Milk 2.27L (4 pints) to basket",
  "Add Sainsbury's British Semi Skimmed Milk 1.13L (2 pints) to basket",
  'Add Cravendale Filtered Semi Skimmed Milk 2L to basket'].map(button)
assert.equal(sandbox.productName(sandbox.choose(milk, { search: 'Milk', amount: 1000, unit: 'ml' })),
  "Sainsbury's British Semi Skimmed Milk 1.13L (2 pints)")

const flour = ["Add Featured, Sainsbury's Plain Flour 1.5kg to basket", 'Add Nectar Price, McDougalls 1.1kg Pre-Sifted Plain Flour to basket',
  "Add Sainsbury's Plain Flour 500g to basket", 'Add Carrs Breadmaker Strong White Flour 1.5kg to basket'].map(button)
assert.equal(sandbox.productName(sandbox.choose(flour, { search: 'Plain flour', amount: 500, unit: 'g' })), "Sainsbury's Plain Flour 500g")
assert.equal(sandbox.productName(sandbox.choose(flour, { search: 'Plain flour', amount: 1000, unit: 'g' })), "Sainsbury's Plain Flour 500g")  // Two bags.
assert.equal(sandbox.packSize('Milk 4 pints'), 2272)
const tomatoes = ["Add Sainsbury's Italian Chopped Tomatoes 4×400g to basket", "Add Sainsbury's Chopped Tomatoes 400g to basket"].map(button)
assert.equal(sandbox.productName(sandbox.choose(tomatoes, { search: 'Chopped tomatoes', amount: 400, unit: 'g' })), "Sainsbury's Chopped Tomatoes 400g")
assert.equal(sandbox.packSize('Tomatoes 4×400g'), 1600)
assert.equal(sandbox.packsNeeded("Sainsbury's Beef Mince 5% Fat 500g", { amount: 1000, unit: 'g' }), 2)
assert.equal(sandbox.packsNeeded("Sainsbury's British Free Range Eggs x6", { amount: 6, unit: '' }), 1)
assert.equal(sandbox.packsNeeded("Sainsbury's Sweet Peppers x3", { amount: 5, unit: '' }), 2)
assert.equal(sandbox.packsNeeded('Hovis Soft White Bread 800g', { amount: 1, unit: '' }), 1)
assert.equal(sandbox.packsNeeded('Mince 250g', { amount: 9000, unit: 'g' }), 6)  // Never more than 6.
// From the full rehearsal's searches (1 November 2026).
const pick = (labels, item) => sandbox.productName(sandbox.choose(labels.map(button), item))
assert.equal(pick(['Add Nectar Price, Walkers Worcester Sauce Lea & Perrins Multipack Crisps 6 x 25g to basket',
  'Add Nectar Price, Lea & Perrins Worcester Sauce 290ml to basket', 'Add Lea & Perrins Worcester Sauce 150ml to basket'],
  { search: 'Lea & Perrins Worcestershire sauce', amount: 30, unit: 'ml' }), 'Lea & Perrins Worcester Sauce 150ml')
const onions = ["Add Sainsbury's Brown Onions x3 to basket", "Add Sainsbury's Onions 1kg to basket", "Add Sainsbury's Onions Loose to basket",
  "Add Sainsbury's Red Onions x3 to basket", "Add Sainsbury's Large Spring Onions to basket", "Add Sainsbury's Spring Onion Bunch, SO Organic 100g to basket"]
assert.equal(pick(onions, { search: 'Onions', amount: 3, unit: '' }), "Sainsbury's Onions 1kg")
assert.equal(pick(["Add Sainsbury's Baby Leaf Spinach 120g to basket", "Add Sainsbury's Mixed Leaf Salad 180g to basket",
  "Add Sainsbury's Sweet Leaf Salad 250g to basket"], { search: 'Mixed salad leaves', amount: 200, unit: 'g' }), "Sainsbury's Mixed Leaf Salad 180g")
assert.equal(pick(["Add Sainsbury's Italian Chopped Tomatoes 4×400g to basket", "Add Sainsbury's Chopped Tomatoes 400g to basket"],
  { search: 'Chopped tomatoes', amount: 800, unit: 'g' }), "Sainsbury's Chopped Tomatoes 400g")
assert.equal(sandbox.packsNeeded("Sainsbury's Chopped Tomatoes 400g", { amount: 800, unit: 'g' }), 2)
assert.equal(sandbox.packsNeeded("Sainsbury's Mixed Leaf Salad 180g", { amount: 200, unit: 'g' }), 1)
assert.equal(sandbox.packsNeeded("Sainsbury's Celery Sticks 250g", { amount: 3, unit: '' }), 1)
assert.equal(sandbox.packsNeeded("Sainsbury's Onions Loose", { amount: 3, unit: '' }), 3)
assert.equal(sandbox.packsNeeded("Sainsbury's Onions 1kg", { amount: 3, unit: '' }), 1)
assert.equal(pick(["Add Sainsbury's Chopped Tomatoes 227g to basket", "Add Sainsbury's Italian Chopped Tomatoes 400g to basket",
  "Add Sainsbury's Italian Chopped Tomatoes 4×400g to basket"], { search: 'Chopped tomatoes', amount: 800, unit: 'g' }),
  "Sainsbury's Italian Chopped Tomatoes 400g")
console.log('extension picks the right products and pack counts')
