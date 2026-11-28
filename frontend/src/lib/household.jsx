import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { get } from './api.js'

// Who's using the app (guest or account), their kitchen and their chefs, shared by every page.
const HouseholdContext = createContext(null)

// `skip`: a cook's shared page needs no household, and asking for one would make a guest household for every
// helper who opens their link.
export function HouseholdProvider({ children, skip = false }) {
  const [household, setHousehold] = useState(null)
  const [skills, setSkills] = useState([])
  const [categories, setCategories] = useState([])
  const [error, setError] = useState(null)
  const reload = useCallback(async () => {
    try {
      const [me, skillList, categoryList] = await Promise.all([get('me'), get('skills'), get('categories')])
      setHousehold(me)
      setSkills(skillList)
      setCategories(categoryList || [])
    } catch (e) {
      setError(e.message)
    }
  }, [])
  useEffect(() => { if (!skip) reload() }, [reload, skip])
  return (
    <HouseholdContext.Provider value={{ household, skills, categories, reload, error }}>
      {children}
    </HouseholdContext.Provider>
  )
}

export function useHousehold() {
  return useContext(HouseholdContext)
}

// Category key -> name, for grouping dishes.
export function useCategoryNames() {
  const { categories } = useHousehold() || {}
  return Object.fromEntries((categories || []).map((c) => [c.key, c.name]))
}
